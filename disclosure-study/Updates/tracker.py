"""Replay a storm watchlist by SEC acceptance time; optionally reopen the primary HTML."""
import argparse
from collections import Counter
from datetime import datetime
import hashlib
import json
from pathlib import Path
import re
import sys
from tempfile import NamedTemporaryFile

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent / "Direct_Evidence" / "Context"))
from recover_context import source_blocks
sys.path.insert(0, str(ROOT.parent / "Full_Filings"))
from replay import as_time, get
from changes import compare_blocks

DESIGN = json.loads((ROOT / "design.json").read_bytes())
EVENT = re.compile(DESIGN["event_regex"], re.I)


def fingerprint(raw):
    return hashlib.sha256(raw).hexdigest()


def load_manifest():
    rows = json.loads((ROOT / "manifest.json").read_bytes())
    if len({r["accession"] for r in rows}) != len(rows):
        raise ValueError("Duplicate accession")
    for row in rows:
        when = as_time(row["accepted_at_utc"])
        if (row["cik"] not in DESIGN["ciks"] or row["form"] not in DESIGN["forms"]
                or not as_time(DESIGN["bulletin_utc"]) <= when < as_time(DESIGN["cutoff_exclusive_utc"])):
            raise ValueError(f"Outside the selection protocol: {row['accession']}")
    return sorted(rows, key=lambda r: (as_time(r["accepted_at_utc"]), r["accession"]))


def read_blocks(row, folder, contact=None):
    path = folder / (row["accession"] + ".htm")
    if path.exists():
        raw = path.read_bytes()
    elif contact:
        raw = get(row["url"], contact)
    else:
        raise ValueError(f"Missing {path.name}. Use --fetch --contact with your identifying SEC contact.")
    if fingerprint(raw) != row["raw_html_sha256"]:
        raise ValueError(f"Primary HTML differs from the frozen source: {row['accession']}")
    if not path.exists():
        folder.mkdir(parents=True, exist_ok=True)
        with NamedTemporaryFile(dir=folder, delete=False) as handle:
            tmp = Path(handle.name)
        try:
            tmp.write_bytes(raw)
            tmp.replace(path)
        finally:
            tmp.unlink(missing_ok=True)
    return source_blocks(raw, row["url"])


def build(rows, folder, contact=None):
    previous = {}
    reports = []
    texts = {}
    for row in rows:
        key, cik = row["accession"], row["cik"]
        blocks = read_blocks(row, folder, contact)
        texts[key] = blocks
        indices = [i for i, block in enumerate(blocks) if EVENT.search(block)]
        anchors = [blocks[i] for i in indices]
        prior_key, prior_indices = previous.get(cik, (None, []))
        prior = [texts[prior_key][i] for i in prior_indices] if prior_key else None
        items = []
        for change in compare_blocks(prior, anchors):
            i = indices[change["current"]["block_index"]]
            old = change["previous"]
            items.append({
                "block": i, "block_sha256": fingerprint(blocks[i].encode()),
                "type": change["type"], "reason": change["reason"],
                "prior_block": prior_indices[old["block_index"]] if old else None,
                "numbers": [{"before": v["previous"]["text"], "after": v["current"]["text"]}
                            for v in change["number_changes"]],
            })
        reports.append({"accession": key, "cik": cik, "issuer": row["issuer"], "form": row["form"],
                        "accepted_at_utc": row["accepted_at_utc"], "report_period": row["report_period"],
                        "url": row["url"], "previous_accession": prior_key, "visible_blocks": len(blocks),
                        "lead": bool(indices), "matches": items})
        previous[cik] = (key, indices)
    return reports, texts


def selected(rows, as_of, cik):
    return [r for r in rows if (not cik or cik == r["cik"]) and
            (as_of is None or as_time(r["accepted_at_utc"]) <= as_of)]


def print_timeline(reports, texts, details):
    print(f"{len(reports)} eligible filings in the selected interval. Times are SEC acceptance in UTC.")
    for row in reports:
        counts = dict(Counter(m["type"] for m in row["matches"]))
        print(f"\n{row['accepted_at_utc']}  {row['issuer']}  {row['form']}  period {row['report_period']}")
        print(f"  {len(row['matches'])} event-name blocks; {counts}.  {row['url']}")
        if details:
            for item in row["matches"]:
                i = item["block"]
                old = item["prior_block"]
                print(f"  [{item['type']}] block {i} (zero based)")
                if old is not None:
                    print("    Previous:", texts[row["previous_accession"]][old])
                for j in range(max(0, i - 1), min(row["visible_blocks"], i + 2)):
                    label = "Match" if j == i else "Context"
                    print(f"    {label} {j}:", texts[row["accession"]][j])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--as-of", type=as_time, help="Include filings through this instant (with UTC offset)")
    parser.add_argument("--since", type=as_time, help="Only show filings strictly after this instant")
    parser.add_argument("--cik", help="Limit to one watchlist CIK")
    parser.add_argument("--raw-dir", type=Path, help="Recompute from accession.htm primary HTML files")
    parser.add_argument("--fetch", action="store_true", help="Restore any missing pinned HTML into --raw-dir")
    parser.add_argument("--contact", help="Your identifying User-Agent for SEC downloads")
    parser.add_argument("--details", action="store_true", help="Print source blocks, neighbors and comparisons")
    parser.add_argument("--json", action="store_true", help="Return machine-readable records and block indices")
    args = parser.parse_args()
    if args.fetch and not (args.raw_dir and args.contact):
        parser.error("--fetch requires --raw-dir and --contact")
    if args.details and (not args.raw_dir or args.json):
        parser.error("--details requires --raw-dir and text output")
    if args.since and args.as_of and args.since > args.as_of:
        parser.error("--since must be at or before --as-of")
    cik = args.cik.zfill(10) if args.cik else None
    if cik and cik not in DESIGN["ciks"]:
        parser.error("Choose a CIK in the published watchlist")
    rows = selected(load_manifest(), args.as_of, cik)
    if args.raw_dir:
        reports, texts = build(rows, args.raw_dir, args.contact if args.fetch else None)
    else:
        recorded = json.loads((ROOT / "timeline.json").read_bytes())
        by_id = {r["accession"]: r for r in recorded}
        reports = [by_id[r["accession"]] for r in rows]
        texts = {}
    if args.since:
        reports = [r for r in reports if as_time(r["accepted_at_utc"]) > args.since]
    if args.json:
        print(json.dumps(reports, ensure_ascii=True, indent=2))
    else:
        print_timeline(reports, texts, args.details)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError) as error:
        sys.exit(str(error))
