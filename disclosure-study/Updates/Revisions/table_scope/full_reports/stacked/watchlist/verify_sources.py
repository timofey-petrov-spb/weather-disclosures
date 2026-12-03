"""Verify original bytes and source passages that distinguish pooled figures from a revision."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

from lxml import html

HERE = Path(__file__).resolve().parent


def verify(directory):
    sources = json.loads((HERE / "filings.json").read_bytes())
    proofs = json.loads((HERE / "reference-spans.json").read_bytes())
    validus = json.loads((HERE.parents[1] / "new_insurers/source-proof.json").read_bytes())
    for source in sources:
        accession = source["accession"]
        raw = (directory / (accession + ".htm")).read_bytes()
        if sha256(raw).hexdigest() != source["sha256"]:
            raise ValueError(f"Original bytes differ: {accession}")
        tree = html.fromstring(raw)
        if accession in proofs:
            spans = proofs[accession]
        else:
            prior, = [r for r in validus if r["url"] == source["url"]]
            spans = prior["context_spans"]
            for path in prior["amount_cell_xpaths"]:
                cell, = tree.xpath(path)
                if " ".join(cell.text_content().split()) != prior["amount_display"]:
                    raise ValueError(f"Different dollar amount at {path}")
        for span in spans:
            node, = tree.xpath(span["xpath"])
            text = " ".join(node.text_content().split())
            if text[span["start"]:span["end"]] != span["quote"]:
                raise ValueError(f"Different text at {accession} {span['xpath']}")
    return len(sources)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw-dir", type=Path, required=True)
    print(f"Verified sources in {verify(parser.parse_args().raw_dir)} original SEC reports.")
