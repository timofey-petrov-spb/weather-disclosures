"""Reopen released observations. For the two repairs, verify the independently labeled current cells and years."""
import argparse
from hashlib import sha256
from pathlib import Path
import re
from lxml import html

from run import HERE, MIXED, POLICIES, decide, inputs, load
from verify_run import verify_observation


def verify(panel, directory):
    selected = 0
    cases, _ = inputs(panel)
    archived = load(HERE / (panel + "-run.json"))
    anchors = load(MIXED / "transfer/source-audit.json") if panel == "blue_james" else []
    for case in cases:
        claim = decide(case, archived["sources"][case["id"]], POLICIES["new"], prefer_net=True)
        if claim["status"] == "review":
            continue
        for side in ("before","after"):
            source = case[side]
            data = (directory / (source["accession"] + ".htm")).read_bytes()
            if sha256(data).hexdigest() != source["sha256"]:
                raise ValueError("Original differs")
            doc = html.fromstring(data, parser=html.HTMLParser(encoding="utf-8"))
            _, numeral = verify_observation(doc, claim[side])
            if anchors:
                entry, = [e for e in anchors if e["id"] == case["id"] and e["side"] == side]
                target, = [a for a in entry["support"] if a["role"] == "event value"]
                proof = claim[side]["evidence"]["amount"]
                if proof["xpath"] != target["xpath"] or entry["display_value"] not in numeral:
                    raise ValueError("Selected a different source amount")
                if "start" in proof and not target["start"] <= proof["start"] < proof["end"] <= target["stop"]:
                    raise ValueError("Selected another occurrence of the same dollar value")
                if claim[side]["period_start"][:4] != source["report_date"][:4]:
                    raise ValueError("Selected the comparative year")
            selected += 1
    return selected


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("panel")
    parser.add_argument("--raw-dir", type=Path, required=True)
    args = parser.parse_args()
    print(f"{verify(args.panel,args.raw_dir)} released endpoints verified against the original filings.")
