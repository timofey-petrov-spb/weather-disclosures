"""Reproduce the two passage tests and audit each automatic comparison."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent))
from changes import compare_blocks
from method import compare_pair


def load(path):
    return json.loads(path.read_bytes())


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def check_evidence(side, span):
    field = side[span["within"]]
    source = field["text"] if isinstance(field, dict) else field
    expected_url = field.get("url", side["url"]) if isinstance(field, dict) else side["url"]
    start, end = span["start"], span["end"]
    if not (0 <= start < end <= len(source) and source[start:end] == span["quote"] and span["url"] == expected_url):
        raise ValueError(f"Evidence does not match {side['accession']} in {span['within']}")
    for child in span.values():
        if isinstance(child, dict) and "within" in child:
            check_evidence(side, child)


def evaluate(cases, refs):
    keys = [r["id"] for r in cases]
    reference = {r["id"]: r for r in refs}
    if len(set(keys)) != len(keys) or len(reference) != len(refs) or set(keys) != reference.keys():
        raise ValueError("Source and reference IDs differ or repeat")
    items = []
    for pair in cases:
        gold = reference[pair["id"]]
        result = compare_pair(pair)
        if result["id"] != pair["id"] or result["status"] not in {"revised","repeated","review"}:
            raise ValueError(f"Invalid prediction for {pair['id']}")
        comparable = gold["status"] in {"revised", "repeated"}
        if comparable and (gold["basis"] not in {"net", "gross"} or
                           any(type(gold[f]) is not int for f in ("before_usd", "after_usd")) or
                           (gold["before_usd"] == gold["after_usd"]) != (gold["status"] == "repeated")):
            raise ValueError(f"Inconsistent source judgment for {pair['id']}")
        if not comparable and gold["status"] != "review":
            raise ValueError(f"Unknown reference status for {pair['id']}")
        asserted = result["status"] != "review"
        if asserted:
            for name in ("before", "after"):
                check_evidence(pair[name], result[f"{name}_evidence"])
        correct = (asserted and comparable and all(gold[key] == result[key] for key in
                   ("status", "before_usd", "after_usd", "basis")) and
                   result["delta_usd"] == gold["after_usd"] - gold["before_usd"])
        baseline = compare_blocks([pair["before"]["text"]], [pair["after"]["text"]])[0]["type"]
        items.append({"id": pair["id"], "issuer": pair["issuer"], "reference": gold["status"],
                      "old_block_label": baseline, "exact_assertion": correct, "result": result})
    asserted = [i for i in items if i["result"]["status"] != "review"]
    old_alerts = [i for i in items if i["old_block_label"] == "number_changed"]
    return {
        "pairs": len(items), "issuers": len({i["issuer"] for i in items}),
        "reference_counts": dict(Counter(i["reference"] for i in items)),
        "exact_assertions": sum(i["exact_assertion"] for i in items),
        "wrong_assertions": sum(not i["exact_assertion"] for i in asserted),
        "withheld_comparable": sum(i["reference"] != "review" and i["result"]["status"] == "review" for i in items),
        "withheld_noncomparable": sum(i["reference"] == i["result"]["status"] == "review" for i in items),
        "old_revision_alerts": len(old_alerts), "old_alerts_on_true_revisions": sum(i["reference"] == "revised" for i in old_alerts),
        "baseline_all_review": {"assertions": 0, "withheld_comparable": sum(i["reference"] != "review" for i in items)},
        "items": items
    }


def run(panel):
    return evaluate(load(panel / "source-pack.json"), load(panel / "reference.json"))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("panel", type=Path)
    parser.add_argument("--check", action="store_true", help="Compare to frozen inputs and the published score")
    args = parser.parse_args()
    result = run(args.panel)
    if args.check:
        for fname, digest in load(ROOT / "run-hashes.json").items():
            if sha(ROOT / fname) != digest:
                raise ValueError(f"File differs from the frozen run: {fname}")
        if result != load(args.panel / "score.json"):
            raise ValueError("Replayed score differs from the published score")
    print(json.dumps(result, indent=2, ensure_ascii=True))
