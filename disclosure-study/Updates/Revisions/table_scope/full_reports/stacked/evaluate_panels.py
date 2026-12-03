"""Compare two frozen readers and an all-review baseline on identical filing pairs."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
FULL = HERE.parent
sys.path.insert(0, str(FULL))
from compare import choose, filing_details
from evaluate import assess, check_new_issuers, load, manifest_path, reference_path, restore, verify_hashes

PANELS = ("laura", "reopened", "unseen")


def inputs(panel):
    if panel == "unseen":
        return load(HERE / "unseen/source-pack.json"), load(HERE / "unseen/reference.json")
    old = "development" if panel == "laura" else "new_insurers"
    return load(manifest_path(old)), load(reference_path(old))


def undecided(case):
    return {**dict.fromkeys(("basis", "before_usd", "after_usd", "delta_usd", "before", "after")),
            "id": case["id"], "status": "review", "reason": "all_review_policy"}


def candidates(source, event, directory, method):
    from locator import locate
    import headings

    filing_details(source)
    raw = (directory / (source["accession"] + ".htm")).read_bytes()
    if sha256(raw).hexdigest() != source["sha256"]:
        raise ValueError(f"Original differs: {source['accession']}")
    if method == "previous":
        return locate(raw, event)
    if method == "hierarchical":
        return headings.locate(raw, event, source)
    raise ValueError(f"Unknown method: {method}")


def run_panel(panel, directory=None, contact=None):
    cases, reference = inputs(panel)
    verify_hashes(HERE, load(HERE / "freeze.json")["sha256"])
    if panel == "unseen":
        check_new_issuers(cases)
        known = {filing_details(p["before"])[0] for p in inputs("reopened")[0]}
        for case in cases:
            if filing_details(case["before"])[0] in known:
                raise ValueError(f"New case overlaps a previously scored issuer: {case['id']}")
    if contact:
        restore(cases, directory, contact)
    archive = HERE / (panel + "-results.json")
    archived = None if directory is not None else load(archive)
    results = {}
    for method in ("all_review", "previous", "hierarchical"):
        if method == "all_review":
            predictions = [undecided(case) for case in cases]
        elif directory is None:
            predictions = [row["prediction"] for row in archived[method]["cases"]]
        else:
            predictions = [choose(case, *(candidates(case[s], case["event"], directory, method)
                           for s in ("before", "after"))) for case in cases]
        results[method] = assess(cases, predictions, reference)
    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("panel", choices=PANELS)
    parser.add_argument("--raw-dir", type=Path)
    parser.add_argument("--contact", help="Download missing originals with your SEC User-Agent")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    if args.contact and args.raw_dir is None:
        parser.error("--contact requires --raw-dir")
    result = run_panel(args.panel, args.raw_dir, args.contact)
    if args.check and result != load(HERE / (args.panel + "-results.json")):
        raise SystemExit("Results differ from the archive")
    print(json.dumps(result, indent=2))

