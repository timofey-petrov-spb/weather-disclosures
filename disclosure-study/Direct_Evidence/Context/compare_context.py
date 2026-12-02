"""Compare the same frozen screens on continuous text from the same seven filings."""
import argparse
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from compare import check, compare, count, screen


def replay(path):
    original = ROOT / "holdout"
    prior = compare(original)
    original_cases = json.loads((original / "source-pack.json").read_bytes())
    by_id = {r["id"]: r for r in original_cases}
    old_results = {r["id"]: r for r in prior["items"]}
    raw = path.read_bytes()
    cases = json.loads(raw)
    fingerprint = hashlib.sha256(raw).hexdigest()
    if fingerprint != "ad3cc75deb516f4f2cee7077f904b6ec9dae18869ae64d04f59ecde879db13bc":
        raise ValueError("Reconstructed context differs from the scored run; check the source and parsing versions")
    items = []
    for case, direct in zip(cases, screen(cases), strict=True):
        id_ = case["id"]
        fields = set(case) - {"text"}
        if fields != set(by_id[id_]) - {"text"} or any(case[k] != by_id[id_][k] for k in fields):
            raise ValueError(f"Original candidate or metadata changed: {id_}")
        old = old_results[id_]
        objection, reason, _ = check(case, case["proposed"])
        items.append({"id": id_, "supported": old["supported"],
                      "advance": {"accept_all": True, "manual_all": False,
                                  "joint_cause": not objection, "direct_quote": not direct["needs_review"]},
                      "joint_cause_reason": reason, "direct_quote_reason": direct["reason"]})
    if [r["id"] for r in items] != list(by_id):
        raise ValueError("Incomplete panel")
    return {"continuous_sha256": fingerprint, "original_file_judgments": prior["reference_sha256"],
            "before": prior["methods"], "after": {k: count(items, k) for k in prior["methods"]},
            "items": items}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("continuous", type=Path)
    report = replay(parser.parse_args().continuous)
    sys.stdout.buffer.write((json.dumps(report, indent=2) + "\n").encode())
