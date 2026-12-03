"""Reproduce the previous and event-period readers on full SEC filings."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
MIXED = HERE.parent
sys.path.insert(0, str(MIXED))
from experiment import panel_inputs, read_side, predict, load, verify_hashes, restore, check_new_issuers, filing_details, assess

PANELS = ("laura", "reopened", "ipc_odyssey", "blue_james", "new_issuers")
OLD = ("prior", "columns", "text")
POLICIES = {"previous": OLD, "new": (*OLD, "period_table", "event_prose")}
KEYS = ("status", "reason", "basis", "before_usd", "after_usd", "delta_usd", "before_candidates", "after_candidates")


def inputs(panel):
    if panel != "new_issuers":
        return panel_inputs("transfer" if panel == "blue_james" else panel)
    fresh = HERE / "new_issuers"
    verify_hashes(fresh, load(fresh / "source-freeze.json")["sha256"])
    cases, reference = (load(fresh / n) for n in ("source-pack.json", "reference.json"))
    check_new_issuers(cases)
    prior = [p for name in PANELS[:-1] for p in inputs(name)[0]]
    prior += load(MIXED.parent / "review/panel/source-pack.json")
    known = {filing_details(p["before"])[0] for p in prior}
    ciks = [filing_details(c["before"])[0] for c in cases]
    if known.intersection(ciks) or len(set(ciks)) != len(ciks):
        raise ValueError("Repeated registrant")
    return cases, reference


def observations(source, event, directory):
    import tables
    import prose

    channels = read_side(source, event, directory)
    raw = (directory / (source["accession"] + ".htm")).read_bytes()
    if sha256(raw).hexdigest() != source["sha256"]:
        raise ValueError("Source bytes changed during the run")
    channels["period_table"] = tables.locate(raw, event, source)
    channels["event_prose"] = prose.locate(raw, event, source)
    return channels


def decide(case, by_side, channels, prefer_net=False):
    decision = predict(case, by_side, channels)
    if prefer_net and decision["reason"] == "several_comparable_loss_measures":
        # A gross and a net series can both be true. Prefer a uniquely supported net series.
        net = {side: {ch: [row for row in rows if row["basis"] == "net"] for ch, rows in groups.items()}
               for side, groups in by_side.items()}
        selected = predict(case, net, channels)
        if selected["status"] in ("repeated", "revised"):
            return {**selected, "reason": "unique_comparable_net_series",
                    "before_candidates": decision["before_candidates"], "after_candidates": decision["after_candidates"]}
    return decision


def evaluate(panel, raw=None, contact=None):
    verify_hashes(HERE, load(HERE / "freeze.json")["sha256"])
    cases, refs = inputs(panel)
    if contact:
        restore(cases, raw, contact)
    archive = load(HERE / (panel + "-run.json"))["sources"] if raw is None else {}
    sources, scores = {}, {}
    decisions = {p: [] for p in POLICIES}
    for case in cases:
        if raw is None:
            by_side = archive[case["id"]]
        else:
            by_side = {s: observations(case[s], case["event"], raw) for s in ("before", "after")}
        sources[case["id"]] = by_side
        for policy, channels in POLICIES.items():
            decisions[policy].append(decide(case, by_side, channels, prefer_net=policy == "new"))
    for policy, rows in decisions.items():
        result = assess(cases, rows, refs)
        scores[policy] = {"pairs": result["pairs"], "counts": result["counts"], "review_queue": result["review_queue"],
                          "cases": [{"id": a["id"], "issuer": a["issuer"], "event": a["event"], "reference": a["reference"],
                                     "outcome": a["outcome"], "decision": {k: a["prediction"][k] for k in KEYS}}
                                    for a in result["cases"]]}
    return {"sources": sources, "policies": scores}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("panel", choices=PANELS)
    parser.add_argument("--raw-dir", type=Path)
    parser.add_argument("--contact", help="Identifying SEC User-Agent")
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--details", action="store_true")
    args = parser.parse_args()
    if args.contact and args.raw_dir is None:
        parser.error("--contact requires --raw-dir")
    result = evaluate(args.panel, args.raw_dir, args.contact)
    if args.check and result != load(HERE / (args.panel + "-run.json")):
        raise SystemExit("Evidence or score differs from archive")
    print(json.dumps(result if args.details else result["policies"], indent=2))
