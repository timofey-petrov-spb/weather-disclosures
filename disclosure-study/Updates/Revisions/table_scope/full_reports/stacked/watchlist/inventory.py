"""Build the eligible filings from SEC submissions, including historical index shards."""
import argparse
from datetime import datetime
import hashlib
import json
from pathlib import Path
import re
import sys

HERE = Path(__file__).resolve().parent
DESIGN = json.loads((HERE / "design.json").read_bytes())
FIELDS = ("form", "accessionNumber", "acceptanceDateTime", "filingDate", "reportDate", "primaryDocument")


def instant(text):
    value = datetime.fromisoformat(text.replace("Z", "+00:00"))
    if value.utcoffset() is None:
        raise ValueError(f"Missing UTC offset: {text}")
    return value


def enumerate_filings(read):
    start, stop = (instant(DESIGN[k]) for k in ("bulletin_utc", "cutoff_exclusive_utc"))
    records = {}
    for cik in DESIGN["issuers"]:
        main = read(f"CIK{int(cik):010d}.json")
        if int(main["cik"]) != int(cik):
            raise ValueError("SEC index belongs to a different registrant")
        tables = [main["filings"]["recent"]]
        for shard in main["filings"]["files"]:
            if shard["filingFrom"] <= stop.date().isoformat() and shard["filingTo"] >= start.date().isoformat():
                tables.append(read(shard["name"]))
        for table in tables:
            for form, accession, accepted, filed, report, filename in zip(*(table[k] for k in FIELDS), strict=True):
                if form not in DESIGN["forms"]:
                    continue
                if not accepted:
                    if start.date().isoformat() <= filed <= stop.date().isoformat():
                        raise ValueError(f"Missing acceptance time for {accession}")
                    continue
                if start <= instant(accepted) < stop:
                    row = {"cik": cik, "accession": accession, "accepted_at_utc": accepted, "report_date": report,
                           "url": f"https://www.sec.gov/Archives/edgar/data/{cik}/{accession.replace('-', '')}/{filename}",
                           "form": form}
                    if records.setdefault(accession, row) != row:
                        raise ValueError(f"Conflicting index rows for {accession}")
    return sorted(records.values(), key=lambda row: (instant(row["accepted_at_utc"]), row["accession"]))


def check(rows):
    expected = json.loads((HERE / "filings.json").read_bytes())
    if [{k: v for k, v in row.items() if k != "sha256"} for row in expected] != rows:
        raise ValueError("SEC inventory differs from the published six-row inventory")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--metadata-dir", type=Path)
    source.add_argument("--contact", help="Identifying User-Agent for the SEC")
    args = parser.parse_args()
    if args.contact:
        sys.path.insert(0, str(HERE.parents[5] / "Full_Filings"))
        from replay import get

    def read(name):
        if args.metadata_dir:
            return json.loads((args.metadata_dir / name).read_bytes())
        return json.loads(get("https://data.sec.gov/submissions/" + name, args.contact))

    rows = enumerate_filings(read)
    check(rows)
    print(f"{len(rows)} eligible periodic filings in the fixed watchlist.")

