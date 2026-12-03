"""Check numerical claims back against source HTML and the earlier independent cell readings."""
import argparse
from hashlib import sha256
from pathlib import Path
import sys

from evaluate_panels import HERE, FULL, inputs, load
sys.path.insert(0, str(FULL))
from verify_evidence import verify_side


def verify(panel, directory):
    cases, _ = inputs(panel)
    gold = {}
    if panel == "laura":
        earlier = load(FULL.parent / "laura/source-proof.json")
        for pair in cases:
            for side in ("before", "after"):
                evidence = earlier[pair[side]["accession"]]
                gold[pair["id"], side] = [evidence["spans"]["text"]["xpath"]]
    elif panel == "reopened":
        gold = {(p["id"], p["side"]): p["amount_cell_xpaths"] for p in load(FULL / "new_insurers/source-proof.json")}
    runs = load(HERE / (panel + "-results.json"))["hierarchical"]["cases"]
    checked = 0
    for case, run in zip(cases, runs, strict=True):
        pred = run["prediction"]
        if case["id"] != pred["id"]:
            raise ValueError("ID mismatch")
        if pred["status"] == "review":
            continue
        for side in ("before", "after"):
            source = case[side]
            raw = (directory / (source["accession"] + ".htm")).read_bytes()
            if sha256(raw).hexdigest() != source["sha256"]:
                raise ValueError("Original differs")
            path = verify_side(raw, pred[side])
            if gold and path not in gold[case["id"], side]:
                raise ValueError(f"Different source cell for {case['id']}, {side}: {path}")
            checked += 1
    return checked


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("panel", choices=("laura", "reopened", "unseen"))
    parser.add_argument("--raw-dir", required=True, type=Path)
    args = parser.parse_args()
    print(f"{verify(args.panel, args.raw_dir)} released endpoints verified in the original documents.")
