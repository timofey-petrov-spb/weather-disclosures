"""Verify the frozen human-reference evidence in the six original SEC filings."""
import argparse
from datetime import datetime
import hashlib
import json
from pathlib import Path

from lxml import html


HERE = Path(__file__).resolve().parent


def read(name):
    return json.loads((HERE / name).read_bytes())


def text(node):
    return " ".join(node.text_content().split())


def element(tree, path):
    matches = tree.xpath(path)
    if len(matches) != 1:
        raise ValueError(f"Expected exactly one element at {path}")
    return matches[0]


def verify(archive):
    pack = read("source-pack.json")
    references = {row["id"]: row for row in read("reference.json")}
    proofs = {(row["id"], row["side"]): row for row in read("source-proof.json")}
    if len(proofs) != 2 * len(pack) or len(references) != len(pack):
        raise ValueError("Incomplete source inventory")
    for pair in pack:
        if datetime.fromisoformat(pair["before"]["accepted_at_utc"].replace("Z", "+00:00")) >= datetime.fromisoformat(pair["after"]["accepted_at_utc"].replace("Z", "+00:00")):
            raise ValueError("Nonchronological filing pair")
        for side in ("before", "after"):
            meta = pair[side]
            proof = proofs[pair["id"], side]
            raw = (archive / (meta["accession"] + ".htm")).read_bytes()
            digest = hashlib.sha256(raw).hexdigest()
            if digest != meta["sha256"] or digest != proof["sha256"] or meta["url"] != proof["url"]:
                raise ValueError(f"Source differs for {meta['accession']}")
            tree = html.fromstring(raw)
            for loc in proof["amount_cell_xpaths"]:
                cell = element(tree, loc)
                if cell.tag != "td" or text(cell) != proof["amount_display"]:
                    raise ValueError(f"Amount differs at {loc}")
            for item in proof["context_spans"]:
                node = element(tree, item["xpath"])
                if text(node)[item["start"]:item["end"]] != item["quote"]:
                    raise ValueError(f"Supporting text differs at {item['xpath']}")
            ref = references[pair["id"]]
            if ref["status"] != "review":
                numeric = int(proof["amount_display"].replace(",", "")) * 1000
                if numeric != ref[side + "_usd"]:
                    raise ValueError(f"Reference differs from USD thousands at {meta['accession']}")
            print(f"{pair['id']} {side}: original, amount cell and context matched")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", required=True, type=Path)
    verify(parser.parse_args().archive)
