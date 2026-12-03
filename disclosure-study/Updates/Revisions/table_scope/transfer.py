"""Replay the three frozen comparison methods on the independently selected Laura cells."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

import guarded
from replay import assess, compare_pair, method_v2
from score import check_evidence
from agreement import agreement


ROOT = Path(__file__).resolve().parent
PANEL = ROOT / "laura"


def load(path):
    return json.loads(path.read_bytes())


def verify_spans(side, record):
    if isinstance(record, dict):
        if "within" in record:
            check_evidence(side, record)
        for value in record.values():
            verify_spans(side, value)


def run():
    for manifest in (ROOT / "freeze.json", ROOT / "guard-freeze.json", PANEL / "source-freeze.json"):
        for name, digest in load(manifest)["sha256"].items():
            if sha256((manifest.parent / name).read_bytes()).hexdigest() != digest:
                raise ValueError(f"Frozen file changed: {name}")
    cases = load(PANEL / "source-pack.json")
    refs = load(PANEL / "reference.json")
    previous_panels = (ROOT.parent / "development", ROOT.parent / "holdout", ROOT.parent / "scoped/holdout")
    previous = {p[s]["accession"] for path in previous_panels for p in load(path / "source-pack.json")
                for s in ("before", "after")}
    current = [p[s]["accession"] for p in cases for s in ("before", "after")]
    if len(set(current)) != len(current) or set(current) & previous:
        raise ValueError("The new panel reuses a filing accession")
    results = {}
    for label, fn in (("earlier_prose", method_v2.compare_pair), ("table", compare_pair), ("guarded_table", guarded.compare_pair)):
        scores = assess(cases, refs, fn)
        for case, row in zip(cases, scores["rows"]):
            prediction = row["prediction"]
            if prediction["id"] != case["id"]:
                raise ValueError("Misaligned prediction")
            for side in ("before", "after"):
                if prediction["status"] != "review":
                    verify_spans(case[side], prediction[side + "_evidence"])
                elif prediction[side + "_usd"] is not None or prediction["delta_usd"] is not None:
                    raise ValueError("A review decision contains a numerical comparison")
        results[label] = scores
    review = agreement(PANEL)
    results["source_readings"] = {key: review[key] for key in ("pairs", "matching", "differing_fields")}
    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Compare the full replay with the archived score")
    args = parser.parse_args()
    result = run()
    if args.check and result != load(PANEL / "results.json"):
        raise SystemExit("The Laura replay differs from the archived result")
    print(json.dumps(result, indent=2))
