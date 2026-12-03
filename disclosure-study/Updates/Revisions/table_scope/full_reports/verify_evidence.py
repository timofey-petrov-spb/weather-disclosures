"""Reopen SEC originals and check the provenance of each numerical output."""
import argparse
from hashlib import sha256
from pathlib import Path
import re
import sys

from evaluate import ROOT, PANELS, load, manifest_path

sys.path.insert(0, str(ROOT.parent / "laura"))
from verify_sources import colrange, visible
from lxml import html


def verify_side(raw, observation):
    doc = html.fromstring(raw, parser=html.HTMLParser(encoding="utf-8"))
    evidence = observation["evidence"]
    elements = {}
    for label, proof in evidence.items():
        if not isinstance(proof, dict) or "xpath" not in proof:
            continue
        path = re.sub(r"/([\w-]+:[\w-]+)", r"/*[name()='\1']", proof["xpath"])
        node, = doc.xpath(path)
        actual = visible(node)
        if proof["text"] not in actual:
            raise ValueError(f"{label} quote differs at {proof['xpath']}")
        if "start" in proof and actual[proof["start"]:proof["end"]] != proof["text"]:
            raise ValueError(f"{label} offsets differ at {proof['xpath']}")
        elements[label] = node
    amount = elements["amount"]
    if visible(amount) != evidence["amount"]["text"]:
        raise ValueError("Selected evidence does not cover the complete monetary cell")
    table = next(amount.iterancestors("table"))
    coords = colrange(table)
    if not coords[amount] <= coords[elements["column"]]:
        raise ValueError("Monetary cell and recorded column are misaligned")
    if "event_row" in elements and elements["event_row"].getparent() is not amount.getparent():
        raise ValueError("Amount belongs to a different event row")
    if "event_definition" in elements and evidence["event_definition"]["table_xpath"] != doc.getroottree().getpath(table):
        raise ValueError("Code definition is linked to a different table")
    return evidence["amount"]["xpath"]


def verify(panel, directory):
    folder = ROOT / panel
    cases = {p["id"]: p for p in load(manifest_path(panel))}
    development_proof = load(ROOT.parent / "laura/source-proof.json") if panel == "development" else None
    checked = 0
    for item in load(folder / "results.json")["cases"]:
        prediction = item["prediction"]
        if prediction["status"] == "review":
            continue
        for side in ("before", "after"):
            source = cases[item["id"]][side]
            raw = (directory / (source["accession"] + ".htm")).read_bytes()
            if sha256(raw).hexdigest() != source["sha256"]:
                raise ValueError("Original SEC bytes differ")
            path = verify_side(raw, prediction[side])
            if development_proof and path != development_proof[source["accession"]]["spans"]["text"]["xpath"]:
                raise ValueError("Selected cell differs from the original independent source review")
            checked += 1
    return checked


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("panel", choices=PANELS)
    parser.add_argument("--raw-dir", type=Path, required=True)
    args = parser.parse_args()
    print(f"Verified the amount cells and source spans for {verify(args.panel, args.raw_dir)} dated observations.")
