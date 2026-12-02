"""Reproduce the filing and evidence-location scores, with optional raw-source verification."""
import argparse
from bisect import bisect_right
from collections import Counter
import json
from pathlib import Path
import unicodedata

from tracker import ROOT, as_time, build, fingerprint, load_manifest


def load(name):
    return json.loads((ROOT / name).read_bytes())


def normalized(text):
    return " ".join(unicodedata.normalize("NFKC", text).casefold().replace("’", "'").split())


def locations(blocks, quote):
    needle = normalized(quote)
    if not needle:
        raise ValueError("An empty quote has no source location")
    parts = [normalized(block) for block in blocks]
    starts = []
    offset = 0
    for part in parts:
        starts.append(offset)
        offset += len(part) + 1
    full_text = " ".join(parts)
    found = []
    i = full_text.find(needle)
    while i != -1:
        found.append([bisect_right(starts, i) - 1, bisect_right(starts, i + len(needle) - 1) - 1])
        i = full_text.find(needle, i + 1)
    return found


def reachable(spans, match_ids, radius):
    return any(i - radius <= start and end <= i + radius
               for start, end in spans for i in match_ids)


def scores(reports, refs, proof):
    reference = {r["accession"]: r for r in refs}
    ids = {r["accession"] for r in reports}
    if len(reference) != len(refs) or len(ids) != len(reports) or ids != reference.keys() or ids != proof.keys():
        raise ValueError("Duplicated or unaligned accessions")
    prior = {}
    items = []
    for r in reports:
        key, cik = r["accession"], r["cik"]
        if r["previous_accession"] != prior.get(cik) or r["lead"] != bool(r["matches"]):
            raise ValueError(f"Inconsistent lead or prior filing in {key}")
        prior[cik] = key
        indices = [m["block"] for m in r["matches"]]
        if len(set(indices)) != len(indices) or any(not 0 <= i < r["visible_blocks"] for i in indices):
            raise ValueError(f"Bad block indices in {key}")
        positions = proof[key]
        if any(not 0 <= start <= end < r["visible_blocks"] for start, end in positions):
            raise ValueError(f"Bad proof position in {key}")
        queue = [m["block"] for m in r["matches"] if m["type"] != "repeated_text"]
        items.append({"accession": key, "lead": r["lead"], "relevant": reference[key]["relevant"],
                      "occurrences": len(positions), "named_block": reachable(positions, indices, 0),
                      "with_neighbors": reachable(positions, indices, 1),
                      "queue_with_neighbors": reachable(positions, queue, 1)})
    counts = Counter(m["type"] for r in reports for m in r["matches"])
    return {
        "filings": len(items), "relevant": sum(i["relevant"] for i in items),
        "true_leads": sum(i["lead"] and i["relevant"] for i in items),
        "false_leads": sum(i["lead"] and not i["relevant"] for i in items),
        "negative_filings": sum(not i["relevant"] for i in items),
        "matched_blocks": sum(counts.values()), "block_types": dict(counts),
        "observations": sum(bool(r["quote"]) for r in refs),
        "located": sum(bool(i["occurrences"]) for i in items),
        "within_named_block": sum(i["named_block"] for i in items),
        "within_one_neighbor": sum(i["with_neighbors"] for i in items),
        "after_collapsing_repeats": sum(i["queue_with_neighbors"] for i in items),
        "items": items
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw-dir", type=Path, help="Rebuild the leads and locate the evidence directly in pinned HTML")
    args = parser.parse_args()
    for fname, h in load("run-hashes.json").items():
        if fingerprint((ROOT / fname).read_bytes()) != h:
            raise ValueError(f"Fingerprint mismatch: {fname}")
    rows = load_manifest()
    refs = load("reference.json")
    reports = load("timeline.json")
    positions = load("proof-blocks.json")
    if [r["accession"] for r in rows] != [r["accession"] for r in reports]:
        raise ValueError("Timeline and manifest ordering differ")
    if args.raw_dir:
        computed, texts = build(rows, args.raw_dir)
        located = {r["accession"]: locations(texts[r["accession"]], r["quote"]) for r in refs}
        if computed != reports or located != positions:
            raise ValueError("Full-source replay differs from archived output")
    result = scores(reports, refs, positions)
    if result != load("score.json"):
        raise ValueError("Scores differ from the published results")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
