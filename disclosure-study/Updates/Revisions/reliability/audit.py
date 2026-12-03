"""Reproduce the quality, review workload and sensitivity of two frozen comparators."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
REVISIONS = HERE.parent
sys.path.insert(0, str(REVISIONS / "scoped"))
from evaluate import FIELDS, PANELS, verify_hashes, verify_spans
from method import compare_pair as first_version
from method_v2 import compare_pair as second_version


METHODS = {"v1": first_version, "v2": second_version}


def load(path):
    return json.loads(path.read_bytes())


def fingerprint(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def verify_inputs():
    verify_hashes(load(REVISIONS / "run-hashes.json"), REVISIONS)
    scoped = REVISIONS / "scoped"
    verify_hashes(load(scoped / "freeze.json")["sha256"], scoped)
    verify_hashes(load(scoped / "run-hashes.json"), scoped)


def visit_orders(ids):
    """Deterministic orders, including forward and reverse, independent of Python's RNG."""
    seen = set()
    candidates = [list(ids), list(reversed(ids))]
    for seed in range(10):
        candidates.append(sorted(ids, key=lambda case: hashlib.sha256(f"{seed}/{case}".encode()).digest()))
    for order in candidates:
        key = tuple(order)
        if key not in seen:
            seen.add(key)
            yield order


def predict_in_order(method, by_id, order):
    results = {}
    for case in order:
        prediction = method(by_id[case])
        if prediction["id"] != case or case in results:
            raise ValueError(f"Unmatched or repeated pair ID: {case}")
        results[case] = prediction
    return results


def classify(pair, prediction, reference):
    comparable = reference["status"] in {"revised", "repeated"}
    if prediction["status"] == "review":
        if any(prediction[field] is not None for field in ("basis", "before_usd", "after_usd", "delta_usd")):
            raise ValueError(f"Review with populated amount or basis: {reference['id']}")
        return "miss" if comparable else "appropriate_review"
    for side in ("before", "after"):
        verify_spans(pair[side], prediction[f"{side}_evidence"])
    correct = (comparable and all(reference[k] == prediction[k] for k in FIELDS)
               and prediction["delta_usd"] == reference["after_usd"] - reference["before_usd"])
    return "exact" if correct else "wrong"


def workload(outcomes):
    counts = Counter(outcomes)
    return {"exact_automatic": counts["exact"], "incorrect_automatic": counts["wrong"],
            "queue": counts["miss"] + counts["appropriate_review"],
            "comparable_in_queue": counts["miss"], "incomparable_in_queue": counts["appropriate_review"]}


def summary(rows):
    output = {"pairs": len(rows),
              "comparable": sum(row["reference"] != "review" for row in rows)}
    for version in (*METHODS, "all_review"):
        output[version] = workload(row[version] for row in rows)
    return output


def sensitivity(rows, field):
    omitted = {}
    for value in sorted({row[field] for row in rows}):
        retained = [row for row in rows if row[field] != value]
        if not retained:
            continue
        scores = summary(retained)
        omitted[value] = {"remaining_pairs": scores["pairs"], "remaining_comparable": scores["comparable"],
                          "v1_exact": scores["v1"]["exact_automatic"], "v2_exact": scores["v2"]["exact_automatic"],
                          "v1_review": scores["v1"]["queue"], "v2_review": scores["v2"]["queue"]}
    return omitted


def audit_panel(directory):
    pairs = load(directory / "source-pack.json")
    reference = load(directory / "reference.json")
    by_id = {row["id"]: row for row in pairs}
    gold = {row["id"]: row for row in reference}
    if len(by_id) != len(pairs) or len(gold) != len(reference) or by_id.keys() != gold.keys():
        raise ValueError(f"Duplicate or unmatched pair IDs in {directory.name}")
    orders = list(visit_orders(by_id))
    runs, stability = {}, {}
    for version, method in METHODS.items():
        runs[version] = predict_in_order(method, by_id, orders[0])
        mismatch = []
        for order in orders[1:]:
            trial = predict_in_order(method, by_id, order)
            mismatch.extend(k for k in by_id if trial[k] != runs[version][k])
        stability[version] = {"different_results": len(mismatch), "affected_ids": sorted(set(mismatch)),
                              "all_predictions_sha256": fingerprint(runs[version])}
    rows = []
    for pair in pairs:
        case = pair["id"]
        row = {k: pair[k] for k in ("id", "issuer", "event")}
        row["reference"] = gold[case]["status"]
        for version in METHODS:
            row[version] = classify(pair, runs[version][case], gold[case])
        row["all_review"] = "appropriate_review" if row["reference"] == "review" else "miss"
        rows.append(row)
    return {"counts": summary(rows),
            "paired_exact_gains": [row["id"] for row in rows if row["v2"] == "exact" and row["v1"] != "exact"],
            "paired_exact_losses": [row["id"] for row in rows if row["v1"] == "exact" and row["v2"] != "exact"],
            "leave_one_issuer_out": sensitivity(rows, "issuer"), "leave_one_storm_out": sensitivity(rows, "event"),
            "orders_executed": len(orders), "full_output_order_check": stability, "pairs": rows}


def run():
    verify_inputs()
    return {panel: audit_panel(path) for panel, path in PANELS.items()}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Compare the replay with the archived audit")
    args = parser.parse_args()
    result = run()
    if args.check and result != load(HERE / "audit.json"):
        raise SystemExit("Replayed metrics or evidence fingerprints differ from the archive")
    print(json.dumps(result, indent=2))
