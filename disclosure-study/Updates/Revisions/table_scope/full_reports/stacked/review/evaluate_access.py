"""Measure access to a pre-specified source span inside the first three suggested passages."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from evaluate_panels import load, restore, verify_hashes, filing_details, inputs


def rank_of_source(cards, targets):
    for rank, card in enumerate(cards, 1):
        for target in targets:
            start, end = target["start"], target["end"]
            if card["xpath"] == target["unit_xpath"] and card["start"] <= start < end <= card["end"]:
                if card["text"][start - card["start"]:end - card["start"]] != target["needle"]:
                    raise ValueError("Coordinates disagree with the original source reading")
                return rank
    return None


def evaluate(raw_dir=None, contact=None):
    verify_hashes(HERE, load(HERE / "freeze.json")["sha256"])
    panel = HERE / "panel"
    verify_hashes(panel, load(panel / "source-freeze.json")["sha256"])
    sources = load(panel / "source-pack.json")
    reference = {(row["id"], row["side"]): row for row in load(panel / "reference.json")}
    known = {filing_details(c["before"])[0] for name in ("laura", "reopened", "unseen") for c in inputs(name)[0]}
    if known.intersection(filing_details(c["before"])[0] for c in sources):
        raise ValueError("Roster overlaps the preceding full-report panels")
    if len(reference) != len(sources) * 2:
        raise ValueError("Incomplete endpoint references")
    if contact:
        restore(sources, raw_dir, contact)
    if raw_dir is not None:
        from retrieve import select
    cached = {} if raw_dir is not None else load(HERE / "results.json")["by_accession"]
    by_accession = {}
    stats = {name: {"hits_at_1": 0, "hits_at_3": 0, "both_endpoints_at_3": 0, "passages_returned": 0}
             for name in ("document_order", "ranked")}
    rows = []
    for case in sources:
        pair_hits = {key: [] for key in stats}
        for side in ("before", "after"):
            source = case[side]
            acc = source["accession"]
            ref = reference[case["id"], side]
            if acc != ref["accession"]:
                raise ValueError("Mismatched filing and reference")
            if raw_dir is not None:
                raw = (raw_dir / (acc + ".htm")).read_bytes()
                if sha256(raw).hexdigest() != source["sha256"]:
                    raise ValueError(f"Original differs: {acc}")
                cards = select(raw, case["event"])
            else:
                cards = cached[acc]
            by_accession[acc] = cards
            ranks = {}
            for policy, totals in stats.items():
                suggestions = cards[policy]
                if len(suggestions) > 3 or any(len(c["text"]) > 540 for c in suggestions):
                    raise ValueError("Review budget exceeded")
                rank = rank_of_source(suggestions, ref["targets"])
                ranks[policy] = rank
                totals["hits_at_1"] += int(rank == 1)
                totals["hits_at_3"] += int(rank is not None)
                totals["passages_returned"] += len(suggestions)
                pair_hits[policy].append(rank is not None)
            rows.append({"id": case["id"], "side": side, "accession": acc, "source_usd": ref["amount_usd"], "ranks": ranks})
        for policy, hits in pair_hits.items():
            stats[policy]["both_endpoints_at_3"] += int(all(hits))
    return {"filings": len(rows), "pairs": len(sources), "metrics": stats, "endpoints": rows, "by_accession": by_accession}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw-dir", type=Path)
    parser.add_argument("--contact")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    if args.contact and args.raw_dir is None:
        parser.error("--contact requires --raw-dir")
    result = evaluate(args.raw_dir, args.contact)
    if args.check and result != load(HERE / "results.json"):
        raise SystemExit("Results differ")
    print(json.dumps(result, indent=2))
