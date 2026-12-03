"""Reproduce the full-filing test or verify its archived predictions offline."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import sys
from tempfile import NamedTemporaryFile

from compare import filing_details, run_pair


ROOT = Path(__file__).resolve().parent
PANELS = ("development", "new_insurers")
FIELDS = ("status", "basis", "before_usd", "after_usd")


def load(path):
    return json.loads(path.read_bytes())


def reference_path(panel):
    if panel == "development":
        return ROOT.parent / "laura/reference.json"
    return ROOT / panel / "reference.json"


def manifest_path(panel):
    return ROOT / panel / ("manifest.json" if panel == "development" else "source-pack.json")


def restore(manifest, directory, contact):
    sys.path.insert(0, str(ROOT.parents[3] / "Full_Filings"))
    from replay import get

    directory.mkdir(parents=True, exist_ok=True)
    for pair in manifest:
        for side in ("before", "after"):
            item = pair[side]
            filing_details(item)
            path = directory / (item["accession"] + ".htm")
            if path.exists():
                continue
            data = get(item["url"], contact)
            if sha256(data).hexdigest() != item["sha256"]:
                raise ValueError(f"Downloaded source differs from the frozen original: {item['accession']}")
            with NamedTemporaryFile(dir=directory, delete=False) as handle:
                temporary = Path(handle.name)
                handle.write(data)
            try:
                temporary.replace(path)
            finally:
                temporary.unlink(missing_ok=True)


def assess(cases, predictions, references):
    ids = [row["id"] for row in cases]
    reference = {ref["id"]: ref for ref in references}
    if (len(reference) != len(references) or len(ids) != len(set(ids)) or set(ids) != reference.keys()
            or [row["id"] for row in predictions] != ids):
        raise ValueError("Prediction, source and reference IDs do not align")
    counts = dict(exact=0, wrong=0, missed=0, correctly_withheld=0)
    rows = []
    for case, pred in zip(cases, predictions):
        ref = reference[case["id"]]
        if ref["status"] not in ("review", "revised", "repeated"):
            raise ValueError(f"Invalid reference for {case['id']}")
        if ref["status"] != "review":
            if (ref["basis"] not in ("gross", "net") or
                any(type(ref[field]) is not int for field in ("before_usd", "after_usd")) or
                (ref["before_usd"] == ref["after_usd"]) != (ref["status"] == "repeated")):
                raise ValueError(f"Inconsistent source amounts: {case['id']}")
        if pred["status"] == "review":
            if any(pred[k] is not None for k in ("before_usd", "after_usd", "delta_usd", "basis")):
                raise ValueError("A review decision contains a numerical claim")
            outcome = "correctly_withheld" if ref["status"] == "review" else "missed"
        else:
            exact = (all(pred[k] == ref[k] for k in FIELDS)
                     and pred["delta_usd"] == ref["after_usd"] - ref["before_usd"])
            outcome = "exact" if exact else "wrong"
            for name in ("before", "after"):
                row = pred[name]
                if (not row["evidence"] or row["period_end"] != case[name]["report_date"] or
                        row["usd"] != pred[name + "_usd"] or row["basis"] != pred["basis"]):
                    raise ValueError(f"Incomplete dated source evidence for {case['id']}")
        counts[outcome] += 1
        rows.append({"id": case["id"], "issuer": case["issuer"], "event": case["event"],
                     "outcome": outcome, "reference": {k: ref[k] for k in FIELDS}, "prediction": pred})
    return {"pairs": len(cases), "issuers": len({filing_details(c["before"])[0] for c in cases}),
            "counts": counts, "review_queue": sum(p["status"] == "review" for p in predictions), "cases": rows}


def verify_hashes(root, manifest):
    for name, digest in manifest.items():
        if sha256((root / name).read_bytes()).hexdigest() != digest:
            raise ValueError(f"Frozen file differs: {name}")


def check_new_issuers(manifest):
    revisions = ROOT.parents[1]
    prior = set()
    for folder in ("development", "holdout", "scoped/holdout", "table_scope/laura"):
        for pair in load(revisions / folder / "source-pack.json"):
            for side in ("before", "after"):
                # The earlier passage manifests also include URLs to exhibits and rendered notes.
                prior.add(int(pair[side]["url"].split("/edgar/data/")[1].split("/")[0]))
    for pair in manifest:
        first, later = (filing_details(pair[side])[0] for side in ("before", "after"))
        if first != later or first in prior:
            raise ValueError(f"New-issuer panel overlaps a prior issuer or mixes entities: {pair['id']}")


def evaluate(panel, raw=None, contact=None, check=False):
    directory = ROOT / panel
    verify_hashes(ROOT, load(ROOT / "freeze.json")["sha256"])
    if check:
        verify_hashes(directory, load(directory / "run-hashes.json"))
    manifest = load(manifest_path(panel))
    if panel == "new_insurers":
        check_new_issuers(manifest)
        verify_hashes(directory, load(directory / "source-freeze.json")["sha256"])
    if contact:
        restore(manifest, raw, contact)
    if raw is not None:
        predictions = [run_pair(case, raw) for case in manifest]
    else:
        predictions = [row["prediction"] for row in load(directory / "results.json")["cases"]]
    result = assess(manifest, predictions, load(reference_path(panel)))
    if check and result != load(directory / "results.json"):
        raise ValueError(f"Replayed evidence or score differs in {panel}")
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("panel", choices=PANELS)
    parser.add_argument("--raw-dir", type=Path, help="Read complete HTML originals named ACCESSION.htm")
    parser.add_argument("--contact", help="Download missing SEC reports using your identifying User-Agent")
    parser.add_argument("--check", action="store_true", help="Verify hashes and compare to the published result")
    args = parser.parse_args()
    if args.contact and args.raw_dir is None:
        parser.error("--contact requires --raw-dir")
    print(json.dumps(evaluate(args.panel, args.raw_dir, args.contact, args.check), indent=2))
