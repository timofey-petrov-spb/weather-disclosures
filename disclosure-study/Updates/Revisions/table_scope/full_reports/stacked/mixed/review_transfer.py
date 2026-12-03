"""Secondary source-access audit with the earlier, unchanged three-passage and all-mention policies."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
import sys

from experiment import HERE, STACKED, load, panel_inputs
sys.path.insert(0, str(STACKED / "review"))
from concordance import collect
from evaluate_access import rank_of_source
from retrieve import select, visible
from lxml import html


def verify_targets(doc, targets):
    for anchor in targets:
        xpath = re.sub(r"/([\w-]+:[\w-]+)", r"/*[name()='\1']", anchor["unit_xpath"])
        node, = doc.xpath(xpath)
        if visible(node)[anchor["start"]:anchor["end"]] != anchor["needle"]:
            raise ValueError(f"Different source span at {xpath}")


def run(directory):
    cases, reference = panel_inputs("transfer")
    positive = {r["id"] for r in reference if r["status"] != "review"}
    audit = {(e["id"], e["side"]): e for e in load(HERE / "transfer/retrieval-anchors.json")}
    rows = []
    for case in cases:
        if case["id"] not in positive:
            continue
        for side in ("before", "after"):
            src = case[side]
            raw = (directory / (src["accession"] + ".htm")).read_bytes()
            if sha256(raw).hexdigest() != src["sha256"]:
                raise ValueError("Wrong filing bytes")
            entry = audit[case["id"], side]
            if entry["accession"] != src["accession"] or not entry["targets"]:
                raise ValueError("Incomplete independent source references")
            targets = entry["targets"]
            verify_targets(html.fromstring(raw), targets)
            policies = {**select(raw, case["event"]), "all_mentions": collect(raw, case["event"])}
            rows.append({"issuer": case["issuer"], "id": case["id"], "side": side, "accession": src["accession"],
                         "reference_spans": targets, "first_three_in_document_order": policies["document_order"],
                         "policies": {p: {"passages": len(cards), "first_hit": rank_of_source(cards, targets)}
                                                                 for p, cards in policies.items()}})
    return rows


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw-dir", type=Path, required=True)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    result = run(args.raw_dir)
    if args.check and result != load(HERE / "review-results.json"):
        raise SystemExit("Secondary audit differs")
    print(json.dumps(result, indent=2))
