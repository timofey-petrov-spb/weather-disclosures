"""Change a single piece of source evidence in memory and rerun the full locator."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import re

from compare import choose
from evaluate import ROOT, load


def checked_bytes(side, directory):
    raw = (directory / (side["accession"] + ".htm")).read_bytes()
    if sha256(raw).hexdigest() != side["sha256"]:
        raise ValueError(f"Original HTML fingerprint differs: {side['accession']}")
    return raw


def edit_cells(raw, mapping):
    from lxml import etree, html

    doc = html.fromstring(raw, parser=html.HTMLParser(encoding="utf-8"))
    for xpath, (old, new) in mapping.items():
        cell, = doc.xpath(xpath)
        node, = [v for v in cell.xpath(".//text()") if v.strip() == old]
        if not node.is_text:
            raise ValueError(f"Expected a direct text node at {xpath}")
        node.getparent().text = node.replace(old, new)
    return etree.tostring(doc, method="html", encoding="utf-8")


def replace_literal(raw, old, new):
    changed, hits = re.subn(re.escape(old), lambda _: new, raw, flags=re.I)
    if not hits:
        raise ValueError("Perturbation did not match the source")
    return changed


def run(directory):
    from locator import locate

    pairs = {p["id"]: p for p in load(ROOT / "development/manifest.json")}
    nsec, cinf = pairs["FT02"], pairs["FT01"]
    output = []

    def trial(name, pair, before_edit=None, after_edit=None, expected=None):
        sides = []
        for side, edit in (("before", before_edit), ("after", after_edit)):
            raw = checked_bytes(pair[side], directory)
            sides.append(locate(edit(raw) if edit else raw, pair["event"]))
        prediction = choose(pair, *sides)
        observed = [prediction[k] for k in ("status", "before_usd", "after_usd")]
        if observed != expected:
            raise ValueError(f"{name}: expected {expected}, observed {observed}")
        output.append({"test": name, "status": observed[0], "before_usd": observed[1], "after_usd": observed[2]})

    rename = lambda raw: replace_literal(raw, b"Cat 2050", b"Cat 9876")
    trial("Rename the event code in row and definition on both dates", nsec, rename, rename,
          ["revised", 11476000, 18000000])
    trial("Disconnect the annual definition from the unchanged row", nsec, None,
          lambda raw: replace_literal(raw, b"Hurricane Laura (Cat 2050)", b"Hurricane Laura (Cat 9876)"),
          ["review", None, None])
    trial("Change only the annual National Security claim count", nsec, None,
          lambda raw: edit_cells(raw, {"/html/body/div[607]/table/tr[21]/td[6]": ("798", "897")}),
          ["revised", 11476000, 18000000])
    trial("Change only the annual National Security loss in thousands", nsec, None,
          lambda raw: edit_cells(raw, {"/html/body/div[607]/table/tr[21]/td[3]": ("18,000", "19,321")}),
          ["revised", 11476000, 19321000])
    trial("Change Cincinnati's short-quarter total and the nine-month Other column", cinf,
          lambda raw: edit_cells(raw, {"/html/body/div[382]/table/tr[18]/td[16]": ("46", "55"),
                                       "/html/body/div[382]/table/tr[18]/td[28]": ("42", "61")}), None,
          ["revised", 46000000, 45000000])
    trial("Change only Cincinnati's nine-month Total cell", cinf,
          lambda raw: edit_cells(raw, {"/html/body/div[382]/table/tr[18]/td[31]": ("46", "52")}), None,
          ["revised", 52000000, 45000000])
    return output


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw-dir", type=Path, required=True)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    result = run(args.raw_dir)
    if args.check and result != load(ROOT / "development/perturbations.json"):
        raise ValueError("Perturbation run differs from archive")
    print(json.dumps(result, indent=2))
