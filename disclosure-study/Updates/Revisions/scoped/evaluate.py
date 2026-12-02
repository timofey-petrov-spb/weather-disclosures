"""Replay the frozen scope comparator on its development and prospective panels."""
import argparse
import hashlib
import json
from pathlib import Path

from method_v2 import compare_pair
from agreement import agreement
from score import check_evidence, evaluate as evaluate_v1


ROOT = Path(__file__).resolve().parent
PANELS = {"initial_examples": ROOT.parent / "development",
          "previously_scored_ian": ROOT.parent / "holdout",
          "prospective_helene_milton": ROOT / "holdout"}
FIELDS = ("status", "basis", "before_usd", "after_usd")
COUNTS = ("exact_assertions", "wrong_assertions", "withheld_comparable", "withheld_noncomparable")


def load(path):
    return json.loads(path.read_bytes())


def verify_hashes(manifest, directory):
    for name, digest in manifest.items():
        if hashlib.sha256((directory / name).read_bytes()).hexdigest() != digest:
            raise ValueError(f"Frozen file changed: {name}")


def verify_spans(side, record):
    """Include nested scope and accounting-definition proofs in the offset check."""
    if isinstance(record, dict):
        if "within" in record:
            check_evidence(side, record)
        for value in record.values():
            verify_spans(side, value)
    elif isinstance(record, list):
        for value in record:
            verify_spans(side, value)


def score_panel(directory):
    pairs = load(directory / "source-pack.json")
    reference = load(directory / "reference.json")
    baseline = evaluate_v1(pairs, reference)
    by_id = {entry["id"]: entry for entry in reference}
    counts = dict.fromkeys(COUNTS, 0)
    rows = []
    for pair in pairs:
        gold = by_id[pair["id"]]
        result = compare_pair(pair)
        if result["id"] != pair["id"] or result["status"] not in {"review", "revised", "repeated"}:
            raise ValueError(f"Invalid prediction for {pair['id']}")
        if result["status"] == "review":
            outcome = "withheld_noncomparable" if gold["status"] == "review" else "withheld_comparable"
            if any(result[key] is not None for key in (*FIELDS[1:], "delta_usd")):
                raise ValueError(f"Withheld result contains a numerical conclusion: {pair['id']}")
        else:
            for side in ("before", "after"):
                evidence = result[f"{side}_evidence"]
                if not evidence["comparable_scope"]["proof"]:
                    raise ValueError(f"Missing scope evidence: {pair['id']}")
                verify_spans(pair[side], evidence)
            matches = (all(gold[field] == result[field] for field in FIELDS)
                       and result["delta_usd"] == gold["after_usd"] - gold["before_usd"])
            outcome = "exact_assertions" if matches else "wrong_assertions"
        counts[outcome] += 1
        rows.append({"id": pair["id"], "issuer": pair["issuer"], "event": pair["event"],
                     "reference": {field: gold[field] for field in FIELDS},
                     "outcome": outcome, "prediction": result})
    return {"pairs": len(pairs), "reference_counts": baseline["reference_counts"],
            "frozen_v1": {key: baseline[key] for key in COUNTS}, "scoped_v2": counts, "items": rows}


def run():
    verify_hashes(load(ROOT / "freeze.json")["sha256"], ROOT)
    result = {name: score_panel(path) for name, path in PANELS.items()}
    result["prospective_source_review"] = agreement(ROOT / "holdout")
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Check all input digests and the archived scores")
    args = parser.parse_args()
    if args.check:
        verify_hashes(load(ROOT / "run-hashes.json"), ROOT)
    scores = run()
    if args.check and scores != load(ROOT / "results.json"):
        raise ValueError("Replayed score differs from the archived result")
    print(json.dumps(scores, indent=2))
