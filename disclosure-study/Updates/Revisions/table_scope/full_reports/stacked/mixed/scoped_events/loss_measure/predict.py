"""Compare two complete SEC filings without accepting source labels or target amounts."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import run as prior

BASE = prior.POLICIES["new"]
ADDED = ("incurred_column", "net_note")
POLICIES = {"previous": BASE, "incurred_only": (*BASE, ADDED[0]),
            "note_only": (*BASE, ADDED[1]), "combined": (*BASE, *ADDED)}


def read(source, event, directory):
    import incurred
    import reserve

    channels = prior.observations(source, event, directory)
    data = (directory / (source["accession"] + ".htm")).read_bytes()
    if sha256(data).hexdigest() != source["sha256"]:
        raise ValueError("Source no longer agrees with manifest")
    channels["incurred_column"] = incurred.locate(data, event, source)
    channels["net_note"] = reserve.locate(data, event, source)
    return channels


def evaluate(manifest, directory=None, recorded=None):
    if (directory is None) == (recorded is None):
        raise ValueError("Supply original documents or a recorded candidate set")
    if len({r["id"] for r in manifest}) != len(manifest):
        raise ValueError("Duplicate case ID")
    prior.verify_hashes(HERE, prior.load(HERE / "freeze.json")["sha256"])
    observations = {}
    decisions = {name: [] for name in POLICIES}
    for case in manifest:
        if recorded is None:
            sides = {side: read(case[side], case["event"], directory) for side in ("before", "after")}
        else:
            sides = recorded[case["id"]]
        observations[case["id"]] = sides
        for name, channels in POLICIES.items():
            decisions[name].append(prior.decide(case, sides, channels, prefer_net=True))
    return {"filings": observations, "decisions": decisions}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("--raw-dir", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--contact", help="Download missing SEC originals with this identifying User-Agent")
    args = parser.parse_args()
    pairs = prior.load(args.manifest)
    if args.contact:
        prior.restore(pairs, args.raw_dir, args.contact)
    result = evaluate(pairs, directory=args.raw_dir)
    args.output.write_bytes((json.dumps(result, indent=2) + "\n").encode())
