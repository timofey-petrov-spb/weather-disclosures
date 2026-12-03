"""Audit released development and regression endpoints in the original SEC HTML."""
import argparse
from copy import deepcopy
from decimal import Decimal
from hashlib import sha256
import json
from pathlib import Path
import re
import sys

from lxml import html

from predict import HERE, prior
from audit_measure import column_coverage, verify_geometry
from verify_run import resolve, verify_observation

PANELS = ("laura", "reopened", "ipc_odyssey", "blue_james", "new_issuers")
SIDES = ("before", "after")


def require(ok, message):
    if not ok:
        raise ValueError(message)


def original_anchors(doc, annotation):
    roles = {}
    for fact in annotation["support"]:
        node = resolve(doc, fact["xpath"])
        text = " ".join(node.text_content().split())
        require(text[fact["start"]:fact["stop"]] == fact["text"], "Independent source annotation moved")
        roles[fact["role"]] = (node, fact)
    return roles


def target_span(doc, evidence, roles):
    amount = evidence["amount"]
    target, fact = roles["event value"]
    require(resolve(doc, amount["xpath"]) is target, "Wrong financial amount at the source")
    require(amount["text"] in fact["text"], "Amount differs from the independent annotation")
    if "start" in amount:
        require(fact["start"] <= amount["start"] < amount["end"] <= fact["stop"],
                "A different occurrence of the same amount was selected")


def incurred_columns(doc, observation, reference, roles):
    evidence = observation["evidence"]
    cell = evidence["amount"]["xpath"]
    selected = resolve(doc,cell)
    geometry = column_coverage(selected.xpath("ancestor::table[1]")[0])
    for role in ("measure","period","year"):
        header = resolve(doc,evidence[role]["xpath"])
        require(header in geometry and set(geometry[selected]) <= set(geometry[header]),
                f"The {role} header does not span the claimed dollar cell")
    target_span(doc, evidence, roles)
    verify_geometry(doc, reference)
    require(cell == reference["incurred"]["value"]["xpath"], "Selected the wrong monetary column")
    names = {evidence[name]["xpath"] for name in ("measure", "period", "year")}
    require(names == {h["xpath"] for h in reference["incurred"]["headers"]},
            "The claimed measure, period and year must be the ones spanning the selected cell")
    require(evidence["event_row"]["xpath"] == reference["row_label"]["xpath"], "Wrong storm row")
    require(resolve(doc, evidence["reinsurance_note"]["xpath"]) is roles["exception"][0],
            "Reinsurance exception refers to another source note")
    require("pre-tax" in observation["measure"] and "underlying property aggregate" in observation["measure"],
            "Released measure omits the tax or treaty qualification")


def signed_printed(text):
    magnitude = Decimal(re.sub(r"[,\s$()]","",text))
    return -magnitude if "(" in text else magnitude


def reconcile_note(doc, observation, source, side, roles):
    evidence = observation["evidence"]
    target_span(doc, evidence, roles)
    subject = roles["amount reconciliation" if side == "before" else "net consolidated loss note"][0]
    note = resolve(doc, evidence["net_note_total"]["xpath"])
    require(subject in note.iterancestors(), "Cited note total is outside the independently annotated note")
    statement = resolve(doc, evidence["consolidated_incurred"]["xpath"])
    require(statement.xpath("ancestor::table[1]")[0] is not note.xpath("ancestor::table[1]")[0],
            "Reconciliation must use two distinct tables")
    require(statement.get("name") == "us-gaap:PolicyholderBenefitsAndClaimsIncurredNet", "Wrong statement concept")
    context_id = note.get("contextref")
    context, = doc.xpath("//*[@id=$ref]",ref=context_id)
    require(statement.get("contextref") == context_id, "Financial statements cover different periods or entities")
    require(not context.xpath(".//*[name()='xbrli:segment' or name()='xbrli:scenario']"),
            "Consolidated net proof names a dimension")
    require(context.xpath(".//*[name()='xbrli:enddate']/text()") == [source["report_date"]] and
            context.xpath(".//*[name()='xbrli:startdate']/text()") == [observation["period_start"]],
            "Consolidated net proof covers a different period")
    require(note.get("unitref") == statement.get("unitref"), "Note and statement use different units")
    unit, = doc.xpath("//*[@id=$ref]",ref=note.get("unitref"))
    require("".join(unit.itertext()).strip() == "iso4217:USD", "The financial note does not report USD")
    note_total = signed_printed(evidence["net_note_total"]["text"])
    if side == "before":
        signed = signed_printed(evidence["note_current"]["text"]) + signed_printed(evidence["prior_display"]["text"])
    else:
        signed = (signed_printed(evidence["note_direct"]["text"]) + signed_printed(evidence["note_assumed"]["text"])
                  + signed_printed(evidence["ceded_display"]["text"]))
    require(signed == note_total, "Signed note components no longer reconcile to the printed total")
    precise = note_total * Decimal(10) ** int(note.get("scale", 0))
    consolidated = signed_printed(evidence["consolidated_incurred"]["text"]) * Decimal(10) ** int(statement.get("scale", 0))
    require(precise == consolidated, "Net note and consolidated statement do not match")
    operating = signed_printed(evidence["operating_total"]["text"])
    require("in millions" in evidence["table_unit"]["text"].lower(), "Development bridge uses a different scale")
    require(evidence["operating_total"]["text"] in roles["loss accounting" if side == "before" else
            "consolidated operating table"][1]["text"], "Independent reading does not corroborate the operating total")
    quantum = Decimal(10) ** operating.as_tuple().exponent
    require(abs(operating - precise / 1_000_000) < quantum / 2, "Operating and note totals do not reconcile at display precision")


def run_path(directory, panel):
    p = directory / (panel + "-run.json")
    return p if p.exists() else directory / "runs" / p.name


def audit(directory, raw):
    annotations = {(r["id"], r["side"]):r for r in prior.load(HERE.parent/"new_issuers/source-audit.json")}
    travelers = prior.load(HERE.parent/"packet_test/measure-audit.json")["column_collision"]
    results = []
    controls = []
    checked_paths = set()
    for panel in PANELS:
        cases, labels = prior.inputs(panel)
        archive = prior.load(run_path(directory,panel))
        rows = archive["decisions"]["combined"]
        previous = archive["decisions"]["previous"]
        require([r["id"] for r in rows] == [c["id"] for c in cases] == [r["id"] for r in previous], "Wrong run roster")
        labels = {item["id"]:item for item in labels}
        for c, claim, earlier in zip(cases,rows,previous,strict=True):
            if panel != "new_issuers":
                require(claim == earlier, "Regression decision or selected money basis changed")
            if claim["status"] == "review":
                continue
            reference = labels[c["id"]]
            require(all(claim[key] == reference[key] for key in ("status","basis","before_usd","after_usd")),
                    "Released endpoints differ from the previously frozen reference")
            require(claim["delta_usd"] == claim["after_usd"] - claim["before_usd"], "Incorrect signed difference")
            for side in SIDES:
                src = c[side]
                data = (raw/(src["accession"]+".htm")).read_bytes()
                require(sha256(data).hexdigest() == src["sha256"], "Original changed")
                doc = html.fromstring(data,parser=html.HTMLParser(encoding="utf-8"))
                obs = claim[side]
                require(obs["usd"] == claim[side+"_usd"] and obs["event"] == c["event"] and obs["period_end"] == src["report_date"],
                        "Observation metadata differ from the filing or output")
                verify_observation(doc, obs)
                proofs = [q for q in obs["evidence"].values() if isinstance(q,dict) and "xpath" in q]
                checked_paths.update((src["accession"],q["xpath"]) for q in proofs)
                if panel == "new_issuers":
                    require(c["id"] in {"EV04","EV05"}, "Unexpected development emission")
                    roles = original_anchors(doc, annotations[c["id"],side])
                    if c["id"] == "EV04":
                        collision = travelers[side]
                        incurred_columns(doc,obs,collision,roles)
                        for alternative in ("estimated_ultimate","other_period_incurred"):
                            if alternative not in collision:
                                continue
                            alt = deepcopy(obs)
                            alt["evidence"]["amount"] = collision[alternative]["value"]
                            require(alt["evidence"]["amount"]["text"] == obs["evidence"]["amount"]["text"],
                                    "Counterfactual no longer displays the same dollar value")
                            try:
                                incurred_columns(doc,alt,collision,roles)
                            except ValueError as exc:
                                controls.append({"accession":src["accession"],"wrong_column":alternative,
                                                 "same_dollars":True,"rejection":str(exc)})
                            else:
                                raise ValueError("Accepted the alternate column's identical numeral")
                    else:
                        reconcile_note(doc,obs,src,side,roles)
                results.append({"panel":panel,"case":c["id"],"side":side,"accession":src["accession"],
                                "usd":obs["usd"],"source_sha256":src["sha256"],"source_amount":obs["evidence"]["amount"],
                                "reopened_evidence_entries":len(proofs)})
    return {"released_endpoints":len(results),"proof_entries":sum(r["reopened_evidence_entries"] for r in results),
            "distinct_source_elements":len(checked_paths),"same_value_wrong_column_checks":controls,"endpoints":results}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runs",type=Path,default=HERE / "development")
    parser.add_argument("--raw-dir",type=Path,required=True)
    parser.add_argument("--check",action="store_true",help="Compare with the published development audit")
    args = parser.parse_args()
    result = audit(args.runs,args.raw_dir)
    if args.check and result != prior.load(HERE/"development-evidence.json"):
        raise SystemExit("Development evidence differs from the published audit")
    print(json.dumps(result,indent=2,ensure_ascii=False))
