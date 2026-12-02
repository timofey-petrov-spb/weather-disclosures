"""Rebuild the SEC accession list for the frozen filing window."""
import argparse
import json
from pathlib import Path

from tracker import DESIGN, as_time, get, load_manifest


def inventory(read):
    start = as_time(DESIGN["bulletin_utc"])
    stop = as_time(DESIGN["cutoff_exclusive_utc"])
    found = {}
    for cik in DESIGN["ciks"]:
        data = read(f"CIK{cik}.json")
        if int(data["cik"]) != int(cik):
            raise ValueError(f"Incorrect issuer in SEC submissions for {cik}")
        tables = [data["filings"]["recent"]]
        for old in data["filings"]["files"]:
            if old["filingFrom"] <= stop.date().isoformat() and old["filingTo"] >= start.date().isoformat():
                tables.append(read(old["name"]))
        for table in tables:
            fields = ("form", "accessionNumber", "acceptanceDateTime", "filingDate", "primaryDocument")
            for form, accession, accepted, filed, document in zip(*(table[k] for k in fields), strict=True):
                if form not in DESIGN["forms"]:
                    continue
                if not accepted:
                    if start.date().isoformat() <= filed <= stop.date().isoformat():
                        raise ValueError(f"Missing acceptance time for {accession}")
                    continue
                if start <= as_time(accepted) < stop:
                    record = (cik, form, as_time(accepted), document)
                    if found.setdefault(accession, record) != record:
                        raise ValueError(f"Conflicting metadata for {accession}")
    return found


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--metadata-dir", type=Path, help="Local SEC submissions JSON files")
    source.add_argument("--contact", help="Download from EDGAR with your identifying User-Agent")
    args = parser.parse_args()

    def read(name):
        if args.metadata_dir:
            return json.loads((args.metadata_dir / name).read_bytes())
        return json.loads(get("https://data.sec.gov/submissions/" + name, args.contact))

    actual = inventory(read)
    expected = {r["accession"]: (r["cik"], r["form"], as_time(r["accepted_at_utc"]), r["primary_document"])
                for r in load_manifest()}
    if expected != actual:
        raise SystemExit("Current SEC inventory differs from the frozen accession list or metadata.")
    print(f"{len(actual)} eligible filings match the published manifest, including forms, times and filenames.")
