"""Screen adjacent full filings for a change in the issuer's gross Ian loss estimate."""
import argparse
from collections import Counter
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent))
from tracker import DESIGN, EVENT, fingerprint, load_manifest, read_blocks
from method import MONEY, compare_pair


GROSS = re.compile(r"\bgross\s+(?:(?:ultimate|estimated|catastrophe)\s+){0,2}loss(?:es)?\b", re.I)
NOTES = re.compile(r"notes to (?:the )?(?:condensed )?consolidated financial statements(?:\s*\(unaudited\))?", re.I)
SCALE = re.compile(r"^\(?(?:all )?(?:amounts|dollars|dollar amounts) in (?:thousands|millions)\b", re.I)
ITEM = re.compile(r"^(?:item\s+\d+[a-z]?\b|part\s+(?:i|ii|iii|iv)\b)", re.I)


def candidates(row, blocks):
    """Keep actual named HTML blocks. Only carry a scale attached to a notes heading."""
    header = None
    in_notes = False
    found = []
    for i, block in enumerate(blocks):
        if ITEM.match(block):
            in_notes, header = False, None
        if NOTES.fullmatch(block):
            in_notes, header = True, None
        if i and in_notes and NOTES.fullmatch(blocks[i - 1]) and SCALE.match(block):
            header = i
        if not (EVENT.search(block) and GROSS.search(block) and "$" in block):
            continue
        # A note with no verified scope label cannot establish the scale of a bare dollar amount.
        if in_notes and header is None and any(not m["scale"] for m in MONEY.finditer(block)):
            found.append((i, header, None))
            continue
        found.append((i, header, {"text": block, "unit_context": blocks[header] if header is not None else "",
                                  "url": row["url"], "accepted_at_utc": row["accepted_at_utc"],
                                  "accession": row["accession"]}))
    return found


def compare_reports(earlier, later, before, after):
    decided = {}
    withheld = Counter()
    for a, _, first in before:
        for b, _, second in after:
            if first is None or second is None:
                withheld["missing_notes_units"] += 1
                continue
            pair = {"id": f"{a}-{b}", "event": DESIGN["event"], "issuer": later["issuer"],
                    "before": first, "after": second}
            result = compare_pair(pair, target_basis="gross")
            if result["status"] == "review":
                withheld[result["reason"]] += 1
                continue
            if result["basis"] != "gross":
                raise ValueError(f"Gross-only query emitted {result['basis']}")
            key = (result["status"], result["before_usd"], result["after_usd"], result["delta_usd"])
            decided.setdefault(key, []).append([a, b])
    groups = [{"status": k[0], "before_usd": k[1], "after_usd": k[2], "delta_usd": k[3],
               "supporting_block_pairs": v} for k, v in decided.items()]
    # A single surviving match is still just a lead if another candidate has unresolved amounts.
    accepted = len(groups) == 1 and not withheld
    return {"before": earlier["accession"], "after": later["accession"], "issuer": later["issuer"],
            "possible_pairs": len(before) * len(after), "withheld_block_pairs": dict(withheld),
            "candidates": groups, "status": groups[0]["status"] if accepted else "review"}


def run(folder):
    reports = []
    pairs = []
    prior = {}
    for row in load_manifest():
        blocks = read_blocks(row, folder)
        choices = candidates(row, blocks)
        reports.append({"accession": row["accession"], "issuer": row["issuer"], "url": row["url"],
                        "accepted_at_utc": row["accepted_at_utc"], "selected": [
                            {"block": i, "sha256": fingerprint(blocks[i].encode()),
                             "units_block": scale, "scope_verified": inp is not None} for i, scale, inp in choices]})
        if row["cik"] in prior:
            previous, old_choices = prior[row["cik"]]
            pairs.append(compare_reports(previous, row, old_choices, choices))
        prior[row["cik"]] = (row, choices)
    return {"reports": reports, "adjacent_pairs": pairs}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw-dir", type=Path, required=True, help="Primary HTML restored through Updates/tracker.py")
    parser.add_argument("--check", action="store_true", help="Require agreement with the published snapshot")
    args = parser.parse_args()
    result = run(args.raw_dir)
    if args.check and json.loads((ROOT / "full-results.json").read_bytes()) != result:
        raise SystemExit("Full filing replay differs from the published results")
    print(json.dumps(result, indent=2, ensure_ascii=True))
