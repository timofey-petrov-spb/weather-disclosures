"""Apply two source-verified reporting-layout extensions to the frozen filing reader."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

from predict import HERE, POLICIES, evaluate, prior

EXTRA = ("period_note", "reserve_layout")
CHANNELS = (*POLICIES["combined"], *EXTRA)


def compare(manifest, base, extra):
    decisions = []
    for case in manifest:
        key = case["id"]
        sides = {s: {**base[key][s], **extra[key][s]} for s in ("before", "after")}
        decisions.append(prior.decide(case, sides, CHANNELS, prefer_net=True))
    return decisions


def calculate(manifest, base, raw):
    import footnote
    import reserve_layout

    prior.verify_hashes(HERE, prior.load(HERE / "cutoff-freeze.json")["sha256"])
    extra = {}
    for case in manifest:
        sides = {}
        for side in ("before", "after"):
            source = case[side]
            data = (raw / (source["accession"] + ".htm")).read_bytes()
            if sha256(data).hexdigest() != source["sha256"]:
                raise ValueError("Original SEC bytes differ")
            sides[side] = {"period_note": footnote.locate(data, case["event"], source),
                           "reserve_layout": reserve_layout.locate(data, case["event"], source)}
        extra[case["id"]] = sides
    return {"additional_candidates": extra, "decisions": compare(manifest, base, extra)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("--raw-dir", type=Path, required=True)
    parser.add_argument("--base", type=Path, help="Reuse a frozen full-filing candidate archive for these documents")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    pairs = prior.load(args.manifest)
    results = prior.load(args.base) if args.base else evaluate(pairs, directory=args.raw_dir)
    result = calculate(pairs, results["filings"], args.raw_dir)
    args.output.write_bytes((json.dumps(result, indent=2) + "\n").encode())
