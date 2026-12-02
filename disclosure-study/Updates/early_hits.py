"""Replay the same explicit event-name search on early 8-K primaries and exhibits."""
import argparse
import json
from pathlib import Path
from urllib.parse import urlsplit

from tracker import EVENT, ROOT, as_time, read_blocks


def scan(filings, folder, contact=None):
    observed = {}
    for row in filings:
        for doc in row["documents"]:
            filename = Path(urlsplit(doc["url"]).path).name
            if not filename.lower().endswith(".htm"):
                raise ValueError(f"Expected a pinned HTML document: {filename}")
            src = {"accession": filename[:-4], "raw_html_sha256": doc["sha256"], "url": doc["url"]}
            blocks = read_blocks(src, folder / row["accession"], contact)
            observed[doc["url"]] = [i for i, block in enumerate(blocks) if EVENT.search(block)]
    return observed


def summary(filings, inventory):
    mapped = {r["accession"]: r for r in filings}
    expected = [r["accession"] for issuer in inventory["issuers"] for r in issuer["eligible"]]
    if len(set(expected)) != len(filings) or set(expected) != mapped.keys():
        raise ValueError("8-K selection does not match the inventory")
    result = []
    for issuer in inventory["issuers"]:
        eligible = sorted(issuer["eligible"], key=lambda r: as_time(r["accepted_at_utc"]))
        first = issuer["first_periodic"]
        counts = {}
        for mode in ("primary_only", "primary_and_exhibits"):
            hits = []
            for entry in eligible:
                row = mapped[entry["accession"]]
                if row["accepted_at_utc"] != entry["accepted_at_utc"]:
                    raise ValueError("Mismatched 8-K acceptance timestamp")
                docs = [doc for doc in row["documents"] if mode == "primary_and_exhibits" or doc["role"] == "primary"]
                if any(doc["blocks"] for doc in docs):
                    hits.append(row)
            earliest = hits[0] if hits else None
            counts[mode] = {
                "hit_filings": len(hits), "first_accession": earliest["accession"] if earliest else None,
                "first_hit_utc": earliest["accepted_at_utc"] if earliest else None,
                "seconds_before_first_10q": int((as_time(first["accepted_at_utc"]) -
                    as_time(earliest["accepted_at_utc"])).total_seconds()) if earliest else None,
            }
        result.append({"issuer": issuer["ticker"], "eligible_8k": len(eligible),
                       "first_10q_utc": first["accepted_at_utc"], **counts})
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw-dir", type=Path, help="Verify SEC documents in accession subdirectories")
    parser.add_argument("--contact", help="Restore any missing original into --raw-dir using this User-Agent")
    args = parser.parse_args()
    if args.contact and not args.raw_dir:
        parser.error("--contact requires --raw-dir")
    filings = json.loads((ROOT / "release-hits.json").read_bytes())
    catalog = json.loads((ROOT / "Early" / "inventory.json").read_bytes())
    if args.raw_dir:
        observed = scan(filings, args.raw_dir, args.contact)
        if observed != {d["url"]: d["blocks"] for f in filings for d in f["documents"]}:
            raise SystemExit("Full-source 8-K results differ from the archive")
    print(json.dumps(summary(filings, catalog), indent=2))
