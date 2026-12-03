"""Compare frozen channels on complete SEC filings and score signed revision pairs."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
STACKED = HERE.parent
sys.path.insert(0, str(STACKED))
from evaluate_panels import inputs, load, verify_hashes, restore, check_new_issuers, filing_details, choose, assess

POLICIES = {"prior": ("prior",), "add_text": ("prior", "text"),
            "add_columns": ("prior", "columns"), "combined": ("prior", "columns", "text")}
PANELS = ("laura", "reopened", "ipc_odyssey", "transfer")


def panel_inputs(panel):
    if panel == "transfer":
        fresh = HERE / "transfer"
        verify_hashes(fresh, load(fresh / "source-freeze.json")["sha256"])
        manifest, references = (load(fresh / name) for name in ("source-pack.json", "reference.json"))
        check_new_issuers(manifest)
        previous = [*inputs("reopened")[0], *inputs("unseen")[0],
                    *load(STACKED / "review/panel/source-pack.json")]
        known = {filing_details(pair["before"])[0] for pair in previous}
        ciks = [filing_details(pair["before"])[0] for pair in manifest]
        if len(set(ciks)) != len(ciks) or known.intersection(ciks):
            raise ValueError("Repeated registrant in new-issuer panel")
        return manifest, references
    return inputs("unseen" if panel == "ipc_odyssey" else panel)


def read_side(source, event, directory):
    import headings
    import amount_columns
    import narrative

    filing_details(source)
    raw = (directory / (source["accession"] + ".htm")).read_bytes()
    if sha256(raw).hexdigest() != source["sha256"]:
        raise ValueError(f"Original differs: {source['accession']}")
    return {name: extract(raw, event, source) for name, extract in (
        ("prior", headings.locate), ("columns", amount_columns.locate), ("text", narrative.locate))}


def predict(case, by_side, channels):
    observations = [[row for ch in channels for row in by_side[side][ch]] for side in ("before", "after")]
    return choose(case, *observations)


def evaluate(panel, directory=None, contact=None):
    verify_hashes(HERE, load(HERE / "freeze.json")["sha256"])
    cases, refs = panel_inputs(panel)
    if contact:
        restore(cases, directory, contact)
    sources = {}
    archived = None if directory is not None else load(HERE / (panel + "-run.json"))["sources"]
    outcomes = {policy: [] for policy in POLICIES}
    for case in cases:
        if directory is None:
            channels = archived[case["id"]]
        else:
            channels = {side: read_side(case[side], case["event"], directory) for side in ("before", "after")}
        sources[case["id"]] = channels
        for policy, included in POLICIES.items():
            outcomes[policy].append(predict(case, channels, included))
    result = {}
    for policy, rows in outcomes.items():
        scored = assess(cases, rows, refs)
        result[policy] = {"counts": scored["counts"], "pairs": scored["pairs"], "review_queue": scored["review_queue"],
                          "cases": [{"id": a["id"], "issuer": a["issuer"], "event": a["event"], "outcome": a["outcome"],
                                     "reference": a["reference"], "decision": {k: a["prediction"][k] for k in (
                                         "status", "reason", "basis", "before_usd", "after_usd", "delta_usd",
                                         "before_candidates", "after_candidates")}} for a in scored["cases"]]}
    return {"sources": sources, "policies": result}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("panel", choices=PANELS)
    parser.add_argument("--raw-dir", type=Path)
    parser.add_argument("--contact", help="Identifying SEC User-Agent to download missing originals")
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--details", action="store_true")
    args = parser.parse_args()
    if args.contact and args.raw_dir is None:
        parser.error("--contact requires --raw-dir")
    result = evaluate(args.panel, args.raw_dir, args.contact)
    if args.check and result != load(HERE / (args.panel + "-run.json")):
        raise SystemExit("Replayed evidence or results differ from the archive")
    print(json.dumps(result if args.details else result["policies"], indent=2))
