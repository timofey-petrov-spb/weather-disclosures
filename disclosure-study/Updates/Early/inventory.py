"""Rebuild the issuer-level Ian 8-K inventory from archived SEC submissions."""

import argparse
from datetime import datetime
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import time


ROOT = Path(__file__).resolve().parent
START = "2022-09-28T19:10:00Z"
NHC = "https://www.nhc.noaa.gov/archive/2022/al09/al092022.update.09281909.shtml"
WATCH = {
    "0001400810": ("HCI", "2022-11-09T21:01:52Z"),
    "0000891166": ("UVE", "2022-11-02T20:31:49Z"),
}
FORMS = ("8-K", "8-K/A")
FIELDS = ("form", "acceptanceDateTime", "filingDate", "reportDate", "accessionNumber", "primaryDocument", "items")


def at(value):
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def filing(cik, row):
    form, accepted, filed, period, accession, primary, items = row
    origin = f"https://www.sec.gov/Archives/edgar/data/{int(cik)}/{accession.replace('-', '')}/"
    return {"accession": accession, "form": form, "accepted_at_utc": accepted,
            "filing_date": filed, "report_date": period, "items": items,
            "index_url": origin + accession + "-index.htm", "primary_url": origin + primary}


def load_bytes(name, directory, contact):
    if directory:
        return (directory / name).read_bytes()
    url = f"https://data.sec.gov/submissions/{name}"
    response = subprocess.run(["curl", "--fail", "--silent", "--show-error", "--max-time", "25",
                               "--user-agent", contact, url], check=True, capture_output=True)
    time.sleep(0.35)
    return response.stdout


def inventory(directory=None, contact=None):
    issuers = []
    for cik, (ticker, limit) in WATCH.items():
        name = f"CIK{cik}.json"
        raw = load_bytes(name, directory, contact)
        data = json.loads(raw)
        if int(data["cik"]) != int(cik):
            raise ValueError(f"Wrong issuer in {name}")
        filings = data["filings"]
        tables = [filings["recent"]]
        archive_sources = []
        for row in filings["files"]:
            if row["filingFrom"] <= limit[:10] and row["filingTo"] >= START[:10]:
                archive = load_bytes(row["name"], directory, contact)
                tables.append(json.loads(archive))
                archive_sources.append({"url": f"https://data.sec.gov/submissions/{row['name']}",
                                        "sha256": hashlib.sha256(archive).hexdigest()})
        in_window = []
        periodic = []
        for table in tables:
            for row in zip(*(table[key] for key in FIELDS), strict=True):
                form, accepted, filed, *_ = row
                if form not in (*FORMS, "10-Q"):
                    continue
                if not accepted:
                    if START[:10] <= filed <= limit[:10]:
                        raise ValueError(f"No SEC acceptance timestamp for {row[4]}")
                    continue
                if form in FORMS and at(START) <= at(accepted) < at(limit):
                    in_window.append(filing(cik, row))
                if form == "10-Q" and at(START) <= at(accepted) <= at(limit):
                    periodic.append(filing(cik, row))
        if (len(periodic) != 1 or at(periodic[0]["accepted_at_utc"]) != at(limit)
                or periodic[0]["report_date"] != "2022-09-30"):
            raise ValueError(f"First September 10-Q cutoff differs for {ticker}")
        if len({row["accession"] for row in in_window}) != len(in_window):
            raise ValueError(f"Duplicate current report accession for {ticker}")
        issuers.append({"ticker": ticker, "issuer": data["name"], "cik": cik,
                        "submissions_url": f"https://data.sec.gov/submissions/{name}",
                        "submissions_sha256": hashlib.sha256(raw).hexdigest(), "archive_sources": archive_sources,
                        "first_periodic": periodic[0],
                        "eligible": sorted(in_window, key=lambda row: at(row["accepted_at_utc"]))})
    return {"public_nhc_at_utc": START, "nhc_source": NHC, "forms": list(FORMS), "issuers": issuers}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--metadata-dir", type=Path, help="Directory with SEC submissions JSON originals")
    source.add_argument("--contact", help="Fetch submissions through SEC with an identifying User-Agent")
    parser.add_argument("--check", action="store_true", help="Compare the case list and 10-Q cutoffs with the saved ones")
    args = parser.parse_args()
    result = inventory(args.metadata_dir, args.contact)
    if args.check:
        archived = json.loads((ROOT / "inventory.json").read_bytes())
        for rebuilt, saved in zip(result["issuers"], archived["issuers"], strict=True):
            for key in ("cik", "eligible", "first_periodic"):
                if rebuilt[key] != saved[key]:
                    raise ValueError(f"Regenerated {key} differs for {rebuilt['ticker']}")
        print(f"Verified {sum(len(issuer['eligible']) for issuer in result['issuers'])} current reports")
    else:
        sys.stdout.buffer.write((json.dumps(result, indent=2, ensure_ascii=False) + "\n").encode("utf-8"))


if __name__ == "__main__":
    main()
