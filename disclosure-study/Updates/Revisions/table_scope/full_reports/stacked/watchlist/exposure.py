"""Reopen the three source locations establishing a dated, named-asset case study."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import sys

from lxml import html

HERE = Path(__file__).resolve().parent


def verify(read):
    sources = json.loads((HERE / "exposure-evidence.json").read_bytes())
    for item in sources:
        raw = read(item)
        doc = html.fromstring(raw)
        node, = doc.xpath(item["xpath"])
        visible = " ".join(node.text_content().split())
        if visible[item["start"]:item["end"]] != item["quote"]:
            raise ValueError(f"{item['kind']} source passage differs")
        if item["kind"] != "bulletin" and sha256(raw).hexdigest() != item["sha256"]:
            raise ValueError(f"{item['kind']} SEC source bytes differ")
        # A site navigation or footer update need not change the historical advisory.
        if item["kind"] == "bulletin" and not all(s in visible for s in ("ADVISORY NUMBER 49", "SEP 13 2008", "0900 UTC")):
            raise ValueError("Wrong National Hurricane Center bulletin")
    return len(sources)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--files", type=Path, help="Local originals named property.htm, bulletin.htm, closure.htm")
    source.add_argument("--contact", help="Identifying HTTP User-Agent")
    args = parser.parse_args()
    if args.contact:
        sys.path.insert(0, str(HERE.parents[5] / "Full_Filings"))
        from replay import get

    def read(item):
        if args.files:
            return (args.files / (item["kind"] + ".htm")).read_bytes()
        return get(item["url"], args.contact)

    print(f"{verify(read)} dated source passages verified.")
