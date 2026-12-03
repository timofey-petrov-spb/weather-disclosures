"""Verify six pinned SEC documents and the manual evidence for each dated filing."""
import argparse
import hashlib
import json
from decimal import Decimal
from pathlib import Path
from lxml import html

HERE = Path(__file__).resolve().parent


def read(name):
    return json.loads((HERE / name).read_bytes())


def require(condition, message):
    if not condition:
        raise ValueError(message)


def verify(archive):
    cases = read("source-pack.json")
    labels = {row["id"]: row for row in read("reference.json")}
    evidence = {(row["id"], row["side"]): row for row in read("source-audit.json")}
    expected = {(case["id"], side) for case in cases for side in ("before", "after")}
    require(len(cases) == len(labels) and set(evidence) == expected, "Unmatched cases")
    count = 0
    for case in cases:
        key = case["id"]
        label = labels[key]
        require(case["before"]["accepted_at_utc"] < case["after"]["accepted_at_utc"], key)
        for side in ("before", "after"):
            source = case[side]
            note = evidence[key, side]
            data = (archive / (source["accession"] + ".htm")).read_bytes()
            require(hashlib.sha256(data).hexdigest() == source["sha256"], source["accession"])
            require(f"/data/{note['cik']}/{source['accession'].replace('-', '')}/" in source["url"], key)
            document = html.fromstring(data, parser=html.HTMLParser(encoding="utf-8"))
            for fact in note["support"]:
                nodes = document.xpath(fact["xpath"])
                require(len(nodes) == 1, str(fact))
                text = " ".join(nodes[0].text_content().split())
                require(text[fact["start"]:fact["stop"]] == fact["text"], str(fact))
                count += 1
            if label["status"] == "review":
                require(label[side + "_usd"] is None and label["basis"] is None, key)
            else:
                value_fact, = [f for f in note["support"] if f["role"] == "event value"]
                require(note["display_value"] in value_fact["text"], key)
                value = Decimal(note["display_value"]) * note["factor_to_usd"]
                require(value == label[side + "_usd"], key)
    print(f"Checked {len(cases)} pairs, {len(evidence)} original SEC documents, {count} source anchors.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", required=True, type=Path)
    verify(parser.parse_args().archive)
