"""Replay four review policies on the same proposed USD amounts."""

import argparse
import hashlib
import json
import sys
from pathlib import Path

from screen import screen

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent / "Attribution"))
from check import check


def verify_hashes(root, checks):
    for path, digest in checks.items():
        if hashlib.sha256((root / path).read_bytes()).hexdigest() != digest:
            raise ValueError(f"Frozen file differs: {path}")


def count(rows, policy):
    passed = [r for r in rows if r["advance"][policy]]
    deferred = [r for r in rows if not r["advance"][policy]]
    return {
        "supported_advanced": sum(r["supported"] for r in passed),
        "unsupported_advanced": sum(not r["supported"] for r in passed),
        "supported_deferred": sum(r["supported"] for r in deferred),
        "unsupported_deferred": sum(not r["supported"] for r in deferred),
        "review_queue": len(deferred)
    }


def compare(directory):
    verify_hashes(ROOT, json.loads((ROOT / "protocol.json").read_bytes())["sha256"])
    guard = ROOT.parent / "Attribution"
    verify_hashes(guard, json.loads((guard / "protocol.json").read_bytes())["sha256"])
    freeze = json.loads((directory / "freeze.json").read_bytes())
    verify_hashes(directory, freeze["sha256"])
    sources = json.loads((directory / "source-pack.json").read_bytes())
    references = json.loads((directory / "reference.json").read_bytes())
    ids = [row["id"] for row in sources]
    reference = {row["id"]: row for row in references}
    if len(set(ids)) != len(ids) or set(ids) != reference.keys() or len(references) != len(ids):
        raise ValueError("Nonunique or misaligned identifiers")
    items = []
    for case, direct in zip(sources, screen(sources), strict=True):
        gold = reference[case["id"]]
        if type(gold["supported"]) is not bool or not gold["evidence"] or gold["evidence"] not in case["text"]:
            raise ValueError(f"Invalid reference for {case['id']}")
        quote = direct["evidence"]
        if quote and case["text"][quote["start"]:quote["end"]] != quote["text"]:
            raise ValueError(f"Evidence offset mismatch at {case['id']}")
        objection, reason, _ = check(case, case["proposed"])
        items.append({"id": case["id"], "issuer": case["issuer"], "event": case["event"],
                      "supported": gold["supported"], "advance": {
                          "accept_all": True, "manual_all": False, "joint_cause": not objection,
                          "direct_quote": not direct["needs_review"]},
                      "objection_check": reason, "direct_check": direct["reason"],
                      "evidence": quote, "rationale": gold["rationale"], "source": case["url"]})
    return {"case_count": len(items), "source_sha256": freeze["sha256"]["source-pack.json"],
            "reference_sha256": freeze["sha256"]["reference.json"],
            "methods": {policy: count(items, policy) for policy in
                        ("accept_all", "manual_all", "joint_cause", "direct_quote")}, "items": items}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("panel", type=Path)
    args = parser.parse_args()
    result = json.dumps(compare(args.panel), indent=2, ensure_ascii=False) + "\n"
    sys.stdout.buffer.write(result.encode("utf-8"))


if __name__ == "__main__":
    main()
