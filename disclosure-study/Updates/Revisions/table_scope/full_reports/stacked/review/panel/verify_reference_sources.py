"""Check manually selected passages and currency ranges against pinned SEC primary HTML."""
import argparse
import hashlib
import json
from pathlib import Path
from lxml import html

HERE = Path(__file__).resolve().parent


def read(name):
    return json.loads((HERE / name).read_bytes())


def require(test, message):
    if not test:
        raise ValueError(message)


def text_at(root, path):
    nodes = root.xpath(path)
    require(len(nodes) == 1, path)
    return " ".join(nodes[0].text_content().split())


def verify(archive):
    cases = read("source-pack.json")
    refs = {(r["id"], r["side"]): r for r in read("reference.json")}
    keys = {(p["id"], side) for p in cases for side in ("before", "after")}
    require(set(refs) == keys, "Missing or unexpected endpoint")
    for case in cases:
        for side in ("before", "after"):
            source = case[side]
            ref = refs[case["id"], side]
            require(source["accession"] == ref["accession"], ref["accession"])
            data = (archive / (source["accession"] + ".htm")).read_bytes()
            require(hashlib.sha256(data).hexdigest() == source["sha256"], source["accession"])
            root = html.fromstring(data, parser=html.HTMLParser(encoding="utf-8"))
            for loc in ref["targets"]:
                unit = text_at(root, loc["unit_xpath"])
                scope = text_at(root, loc["scope_xpath"])
                require(unit[loc["start"]:loc["end"]] == loc["needle"], str(loc))
                require(unit[loc["context_start"]:loc["context_end"]] == loc["context"], str(loc))
                require(loc["context_start"] <= loc["start"] < loc["end"] <= loc["context_end"], str(loc))
                require(scope[loc["scope_start"]:loc["scope_end"]] == ref["scope"], str(loc))
    print(f"Verified currency, storm context and segment for {len(keys)} original filings.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", required=True, type=Path)
    verify(parser.parse_args().archive)
