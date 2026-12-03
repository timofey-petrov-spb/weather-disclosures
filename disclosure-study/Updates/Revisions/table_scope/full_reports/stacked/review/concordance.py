"""Post-hoc workload diagnostic: show each distinct occurrence window in filing order."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import re

from evaluate_access import HERE, load, rank_of_source


def collect(raw, event):
    from lxml import html
    from retrieve import BLOCKS, hidden, passage, visible

    doc = html.fromstring(raw)
    tree = doc.getroottree()
    term = re.sub(r"^Hurricane\s+", "", event, flags=re.I)
    pattern = re.compile(r"\b" + re.escape(term) + r"\b", re.I)
    found = []
    for node in doc.xpath(BLOCKS):
        row = node.tag == "tr"
        if row and node.xpath(".//table"):
            continue
        if not row and node.xpath(".//p|.//div|.//li|.//table"):
            continue
        if hidden(node) or any(hidden(el) for el in node.xpath(".//*[@hidden or @style or local-name()='ix:hidden']")):
            continue
        text = visible(node)
        seen = set()
        for match in pattern.finditer(text):
            start, excerpt = passage(text, match)
            if start in seen:
                continue
            seen.add(start)
            found.append({"xpath": tree.getpath(node), "start": start, "end": start + len(excerpt), "text": excerpt})
    return found


def diagnose(directory, show=None):
    references = {r["accession"]: r for r in load(HERE / "panel/reference.json")}
    short = load(HERE / "results.json")["by_accession"]
    rows = []
    for pair in load(HERE / "panel/source-pack.json"):
        for side in ("before", "after"):
            source = pair[side]
            acc = source["accession"]
            raw = (directory / (acc + ".htm")).read_bytes()
            if sha256(raw).hexdigest() != source["sha256"]:
                raise ValueError(f"Original differs: {acc}")
            passages = collect(raw, pair["event"])
            if show == acc:
                return passages
            targets = references[acc]["targets"]
            approved = {t["unit_xpath"] for t in targets}
            rows.append({"accession": acc, "issuer": pair["issuer"], "side": side, "windows": len(passages),
                         "first_matching_window": rank_of_source(passages, targets),
                         "approved_unit_in_ranked_3": any(r["xpath"] in approved for r in short[acc]["ranked"])})
    if show:
        raise ValueError("Accession is outside this panel")
    return rows


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw-dir", type=Path, required=True)
    parser.add_argument("--show", help="Display windows for a single accession")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    result = diagnose(args.raw_dir, args.show)
    if args.check and result != load(HERE / "concordance-results.json"):
        raise SystemExit("Results differ")
    print(json.dumps(result, indent=2))
