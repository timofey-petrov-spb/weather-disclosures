"""Replay the source-locked development repairs and both transfer cohorts offline."""
import argparse
import json
from pathlib import Path

from cutoff import compare as compare_with_cutoff
from packet_model import validate
from predict import HERE, evaluate, prior

SIDES = ("before", "after")


def enforce(condition, text):
    if not condition:
        raise ValueError(text)


def replay_model(packets, rows):
    enforce([p["id"] for p in packets] == [r["id"] for r in rows], "Model response order differs")
    for packet, recorded in zip(packets, rows, strict=True):
        error = None
        try:
            decision = validate(packet, json.loads(recorded["raw_output"]))
        except (ValueError, KeyError, TypeError, AttributeError) as exc:
            error = str(exc)
            decision = {"id": packet["id"], "status": "review", "reason": "Model output failed source validation."}
        enforce(decision == recorded["decision"] and error == recorded["validation_error"], "Archived model decision differs")
    return [r["decision"] for r in rows]


def compare(manifest, refs, decisions, judgments):
    ids = [r["id"] for r in manifest]
    gold = {r["id"]: r for r in refs}
    enforce(len(gold) == len(refs) == len(ids) and set(ids) == set(gold) and
            [r["id"] for r in decisions] == ids, "Unmatched evaluation inventory")
    issued = {r["id"] for r in decisions if r["status"] != "review"}
    enforce(issued == set(judgments), "A released comparison needs an explicit accounting-definition judgment")
    counts = dict(supported=0, issued=len(issued), numeric_matches=0, full_matches=0, wrong_releases=0,
                  missed_on_referral=0, controls=0, controls_withheld=0, referred=len(ids)-len(issued))
    outcomes = []
    for case, decision in zip(manifest, decisions, strict=True):
        key = case["id"]
        ref = gold[key]
        eligible = ref["status"] != "review"
        counts["supported" if eligible else "controls"] += 1
        if key not in issued:
            category = "missed_on_referral" if eligible else "controls_withheld"
            counts[category] += 1
            outcomes.append({"id": key, "outcome": category})
            continue
        same_dollars = eligible and all(decision[k] == ref[k] for k in ("before_usd", "after_usd", "status")) and (
            decision["delta_usd"] == ref["after_usd"] - ref["before_usd"])
        counts["numeric_matches"] += int(same_dollars)
        full = same_dollars and decision["basis"] == ref["basis"] and judgments[key]["same_financial_definition"]
        category = "full_matches" if full else "wrong_releases"
        counts[category] += 1
        outcomes.append({"id": key, "outcome": category, "matching_numbers": bool(same_dollars)})
    return {"counts": counts, "cases": outcomes}


def known():
    result = {}
    for panel in prior.PANELS:
        manifest, refs = prior.inputs(panel)
        archive = prior.load(HERE / "development" / (panel + "-run.json"))
        fresh = evaluate(manifest, recorded=archive["filings"])
        enforce(fresh == archive, "Development policy differs: " + panel)
        result[panel] = {name: prior.assess(manifest, prediction, refs)["counts"]
                         for name, prediction in fresh["decisions"].items()}
        cutoff = prior.load(HERE / "development" / (panel + "-cutoff.json"))
        final = compare_with_cutoff(manifest, archive["filings"], cutoff["additional_candidates"])
        enforce(final == cutoff["decisions"], "Development cutoff decisions changed")
        result[panel]["with_cutoff"] = prior.assess(manifest, final, refs)["counts"]
    return result


def independent(folder):
    manifest = prior.load(folder / "source-pack.json")
    refs = prior.load(folder / "reference.json")
    hashes = prior.load(folder / "decision-seal.json")["sha256"]
    prior.verify_hashes(folder, hashes)
    prior.verify_hashes(folder, prior.load(folder / "source-freeze.json")["sha256"])
    predictions = prior.load(folder / "predictions.json")
    enforce(evaluate(manifest, recorded=predictions["filings"]) == predictions, "Different cached filing results")
    decisions = dict(predictions["decisions"])
    # The 2022 pair was opened before the cutoff repair; its extension output has a separate seal.
    late_seal = folder / "cutoff-seal.json"
    if late_seal.exists():
        prior.verify_hashes(folder, prior.load(late_seal)["sha256"])
    if "cutoff.json" in hashes or late_seal.exists():
        prior.verify_hashes(HERE, prior.load(HERE / "cutoff-freeze.json")["sha256"])
        updated = prior.load(folder / "cutoff.json")
        check = compare_with_cutoff(manifest, predictions["filings"], updated["additional_candidates"])
        enforce(check == updated["decisions"], "Different reporting-date note result")
        decisions["with_cutoff"] = check
    if "packets.json" in hashes:
        packets = prior.load(folder / "packets.json")
        enforce(len(manifest) == len(packets), "Missing model packets")
        for case, packet in zip(manifest, packets, strict=True):
            enforce(all(case[k] == packet[k] for k in ("id", "event", "issuer")), "Different packet issuer/event")
            for side in SIDES:
                enforce(case[side]["sha256"] == packet[side]["sha256"] and case[side]["accession"] == packet[side]["accession"],
                        "Different original SEC source")
        for model in ("1p5b", "8b"):
            filename = model + ".json"
            if filename in hashes:
                decisions[model] = replay_model(packets, prior.load(folder / filename))
    audit = prior.load(folder / "source-judgments.json")
    enforce(set(audit) == set(decisions), "Semantic audit and registered methods differ")
    scores = {name: compare(manifest, refs, rows, audit[name]) for name, rows in decisions.items()}
    for model in ("1p5b", "8b"):
        if model not in decisions:
            continue
        # The model can add a proposal only if the primary deterministic reader abstained.
        use_rules = {r["id"] for r in decisions["combined"] if r["status"] != "review"}
        merged = [left if left["id"] in use_rules else right for left, right in
                  zip(decisions["combined"], decisions[model], strict=True)]
        reviews = {k: v for k, v in audit[model].items() if k not in use_rules}
        scores["rules_then_" + model] = compare(manifest, refs, merged, {**reviews, **audit["combined"]})
    return scores


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Verify archive digests and compare recomputed results")
    args = parser.parse_args()
    if args.check:
        prior.verify_hashes(HERE, prior.load(HERE / "archive-hashes.json"))
    result = {"development": known()}
    seen = {prior.filing_details(c["before"])[0] for p in prior.PANELS for c in prior.inputs(p)[0]}
    for panel in ("historical", "modern"):
        folder = HERE / panel
        manifest = prior.load(folder / "source-pack.json")
        prior.check_new_issuers(manifest)
        ciks = [prior.filing_details(c["before"])[0] for c in manifest]
        enforce(not seen.intersection(ciks) and len(set(ciks)) == len(ciks), "Repeated issuer in paired cohorts")
        seen.update(ciks)
        result[panel] = independent(folder)
    result["later_year"] = independent(HERE / "later_year")
    if args.check:
        enforce(result == prior.load(HERE / "results.json"), "Published evaluation differs")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
