"""Reconstruct the work queue using only filings accepted by the requested instant."""
import argparse
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
from inventory import DESIGN, instant
sys.path.insert(0, str(HERE.parent))
from evaluate_panels import candidates, choose, filing_details, load, verify_hashes


def replay(as_of, inventory, read):
    t = instant(as_of)
    if t >= instant(DESIGN["cutoff_exclusive_utc"]):
        raise ValueError("As-of time outside the study window")
    history = {}
    records = []
    for row in sorted(inventory, key=lambda x: (instant(x["accepted_at_utc"]), x["accession"])):
        accepted = instant(row["accepted_at_utc"])
        if not instant(DESIGN["bulletin_utc"]) <= accepted <= t:
            continue
        cik = row["cik"]
        if cik not in DESIGN["issuers"] or row["form"] not in DESIGN["forms"] or filing_details(row)[0] != int(cik):
            raise ValueError("Invalid issuer or filing in the published inventory")
        observations = read(row)
        entry = {"cik": cik, "accession": row["accession"], "available_utc": row["accepted_at_utc"],
                 "candidate_count": len(observations), "decision": None}
        prior = history.get(cik)
        sequence = 0
        if prior:
            former, previous_obs, previous_sequence = prior
            sequence = previous_sequence + 1
            pair = {"id": f"IKE{cik}-{sequence}", "issuer": DESIGN["issuers"][cik],
                    "event": DESIGN["event"], "before": former, "after": row}
            entry["decision"] = choose(pair, previous_obs, observations)
            entry["prior_accession"] = former["accession"]
        history[cik] = row, observations, sequence
        records.append(entry)
    return records


def observations(as_of, directory=None):
    verify_hashes(HERE.parent, load(HERE.parent / "freeze.json")["sha256"])
    by_id = None if directory is not None else load(HERE / "observations.json")
    def read(row):
        if directory is None:
            return by_id[row["accession"]]
        return candidates(row, DESIGN["event"], directory, "hierarchical")
    return replay(as_of, load(HERE / "filings.json"), read)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--as-of", default="2009-03-31T23:59:59Z")
    parser.add_argument("--raw-dir", type=Path)
    parser.add_argument("--check", action="store_true", help="Compare the visible prefix to archived decisions")
    args = parser.parse_args()
    result = observations(args.as_of, args.raw_dir)
    if args.check:
        archived = [r for r in load(HERE / "timeline.json") if instant(r["available_utc"]) <= instant(args.as_of)]
        if archived != result:
            raise SystemExit("Timeline differs")
    print(json.dumps(result, indent=2))

