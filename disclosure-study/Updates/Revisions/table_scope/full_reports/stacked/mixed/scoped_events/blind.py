"""Build packets and automatic decisions from an unlabeled filing manifest."""
import argparse
import json
from pathlib import Path

from packets import make
from run import HERE, POLICIES, decide, load, observations, verify_hashes


def blind(manifest, directory):
    verify_hashes(HERE, load(HERE / "freeze.json")["sha256"])
    packets, forecasts = [], []
    for case in manifest:
        packets.append(make(case,directory))
        candidate_set = {s: observations(case[s],case["event"],directory) for s in ("before","after")}
        claim = decide(case,candidate_set,POLICIES["new"],prefer_net=True)
        forecasts.append({k:claim[k] for k in ("id","status","basis","before_usd","after_usd","delta_usd","reason")})
    return packets,forecasts


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("--raw-dir", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    args.output_dir.mkdir(exist_ok=True,parents=True)
    outputs = blind(load(args.manifest), args.raw_dir)
    for name,value in zip(("packets","automatic-decisions"),outputs,strict=True):
        (args.output_dir / (name + ".json")).write_bytes((json.dumps(value,indent=2) + "\n").encode())
