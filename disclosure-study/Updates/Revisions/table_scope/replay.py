"""Reproduce the selected-cell experiment and the separate supplied-context check."""
import argparse
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path

import guarded
from table_method import compare_pair, method_v2


ROOT = Path(__file__).resolve().parent
OLD = ROOT.parent / "scoped/holdout"


def load(path):
    return json.loads(path.read_bytes())


def assess(source, references, method):
    refs = {ref["id"]: ref for ref in references}
    if len(refs) != len(references) or len(source) != len(refs) or {pair["id"] for pair in source} != refs.keys():
        raise ValueError("Source and reference IDs differ or repeat")
    rows = []
    counts = dict(exact=0, wrong=0, missed=0, withheld_noncomparable=0)
    for pair in source:
        ref = refs[pair["id"]]
        result = method(pair)
        if result["status"] == "review":
            outcome = "withheld_noncomparable" if ref["status"] == "review" else "missed"
        else:
            exact = (all(result[name] == ref[name] for name in ("basis", "before_usd", "after_usd", "status"))
                     and result["delta_usd"] == ref["after_usd"] - ref["before_usd"])
            outcome = "exact" if exact else "wrong"
        counts[outcome] += 1
        rows.append({"id": pair["id"], "outcome": outcome, "prediction": result})
    return {"counts": counts, "rows": rows}


def augmented(source):
    records = deepcopy(source)
    sides = {side["accession"]: side for pair in records for side in (pair["before"], pair["after"])}
    for item in load(ROOT / "context-supplement.json"):
        side = sides[item["accession"]]
        if item["field"] in side:
            raise ValueError("Supplement would overwrite an existing source field")
        side[item["field"]] = item["text"]
    return records


def run():
    for freeze in ("freeze.json", "guard-freeze.json"):
        for name, digest in load(ROOT / freeze)["sha256"].items():
            if sha256((ROOT / name).read_bytes()).hexdigest() != digest:
                raise ValueError(f"Frozen file differs: {name}")
    baseline = load(OLD / "source-pack.json")
    reference = load(OLD / "reference.json")
    result = {"earlier_version_original_input": assess(baseline, reference, method_v2.compare_pair),
              "table_version_original_input": assess(baseline, reference, compare_pair),
              "table_version_with_four_analyst_selected_fields": assess(augmented(baseline), reference, compare_pair)}
    for name, data in (("original_input", baseline), ("with_four_analyst_selected_fields", augmented(baseline))):
        guarded_run = assess(data, reference, guarded.compare_pair)
        original_rows = result["table_version_" + name]["rows"]
        result["guarded_" + name] = {"counts": guarded_run["counts"], "identical_to_first_table_rule":
                                     sum(a == b for a, b in zip(original_rows, guarded_run["rows"]))}
    for name in ("development", "holdout"):
        panel = ROOT.parent / name
        pairs = load(panel / "source-pack.json")
        previous = [method_v2.compare_pair(p) for p in pairs]
        actual = [compare_pair(p) for p in pairs]
        result["ian_" + name] = {"pairs": len(pairs), "identical_to_v2": sum(row == old for row, old in zip(actual, previous))}
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    result = run()
    if args.check and result != load(ROOT / "results.json"):
        raise SystemExit("Results differ from the archived replay")
    print(json.dumps(result, indent=2))
