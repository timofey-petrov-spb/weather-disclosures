"""Replay selected PENN insurance disclosures by EDGAR acceptance time."""

import argparse
from datetime import datetime
import json
from pathlib import Path


def instant(value):
    try:
        timestamp = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise argparse.ArgumentTypeError("Use an ISO timestamp with an offset, e.g. 2021-02-26T21:53:18Z") from exc
    if timestamp.utcoffset() is None:
        raise argparse.ArgumentTypeError("Include Z or an explicit timezone offset")
    return timestamp


def available(records, cutoff):
    return sorted((r for r in records if instant(r["accepted_at_utc"]) <= cutoff),
                  key=lambda r: instant(r["accepted_at_utc"]))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--as-of", required=True, type=instant, help="Inclusive date and time with a UTC offset")
    parser.add_argument("--json", action="store_true", help="Include the source excerpts and SEC index URLs")
    args = parser.parse_args()
    data = json.loads(Path(__file__).with_name("records.json").read_bytes())
    records = available(data["records"], args.as_of)
    if args.json:
        print(json.dumps({"as_of": args.as_of.isoformat(), "case": data["case"], "records": records}, indent=2))
        return
    print(f"{len(records)} of {len(data['records'])} source-reviewed filings available by this cutoff.")
    for row in records:
        print(f"\n{row['accepted_at_utc']} | {row['form']} | reporting period ended {row['period_end']}")
        for obs in row["observations"]:
            print(f"  ${obs['amount_usd']:,} | {obs['scope']} | {obs['status']}")
        print(f"  {row['source']}")


if __name__ == "__main__":
    main()
