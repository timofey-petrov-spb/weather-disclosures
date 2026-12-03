"""Reopen released rule observations, checking their citations against the two SEC originals."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

from lxml import html

from predict import prior
from verify_run import verify_observation


def verify(folder, raw):
    manifest = prior.load(folder / "source-pack.json")
    notes = {(r["id"], r["side"]): r for r in prior.load(folder / "source-audit.json")}
    channels = prior.load(folder / "predictions.json")["decisions"]["combined"]
    cutoff = folder / "cutoff.json"
    if cutoff.exists():
        channels = prior.load(cutoff)["decisions"]
    rows = []
    for case, pred in zip(manifest, channels, strict=True):
        if pred["id"] != case["id"]:
            raise ValueError("Unmatched filing pair")
        if pred["status"] == "review":
            continue
        for side in ("before", "after"):
            source = case[side]
            data = (raw / (source["accession"] + ".htm")).read_bytes()
            if sha256(data).hexdigest() != source["sha256"]:
                raise ValueError("Original SEC document differs")
            doc = html.fromstring(data, parser=html.HTMLParser(encoding="utf-8"))
            obs = pred[side]
            verify_observation(doc, obs)
            cited = obs["evidence"]["amount"]
            targets = [a for a in notes[case["id"], side]["support"] if a["role"] == "event value"]
            aligned = any(a["xpath"] == cited["xpath"] and
                          (("start" in cited and a["start"] <= cited["start"] < cited["end"] <= a["stop"])
                           or ("start" not in cited and a["text"].strip() == cited["text"].strip()))
                          for a in targets)
            rows.append({"id": case["id"], "side": side, "accession": source["accession"], "usd": obs["usd"],
                         "evidence_entries": len(obs["evidence"]), "amount": cited,
                         "exact_independent_amount_location": aligned})
    return rows


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--raw-dir", type=Path, required=True)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    result = verify(args.folder, args.raw_dir)
    if args.check and result != prior.load(args.folder / "filing-proofs.json"):
        raise SystemExit("Released filing citations differ.")
    print(json.dumps(result, indent=2))
