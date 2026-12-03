"""Source checks for the retrospective CSS-layout repair; accepts a source-pack and unmodified filing bytes."""
import argparse
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import re
import sys
import unittest

from lxml import html

import reserve_layout as reader
from verify_run import resolve, verify_observation


def original(raw):
    return html.fromstring(raw,parser=html.HTMLParser(encoding="utf-8"))


def edited(raw, evidence, transform):
    doc = original(raw)
    node = resolve(doc,evidence["xpath"])
    transform(node)
    return html.tostring(doc,encoding="utf-8")


def as_line(node, txt):
    for child in list(node):
        node.remove(child)
    node.text = txt


def changed_text(old,new):
    def edit(node):
        text = reader.visible(node)
        if old not in text:
            raise ValueError("Mutation selected the wrong source")
        as_line(node,text.replace(old,new,1))
    return edit


def replace_fact(number):
    def edit(node):
        fact, = node.xpath(".//*[name()='ix:nonfraction']")
        fact.text = number
    return edit


def duplicate_fact(node):
    fact, = node.xpath(".//*[name()='ix:nonfraction']")
    fact.addnext(deepcopy(fact))


def audit(manifest,raw_dir):
    case, = [c for c in manifest if "everest" in c["issuer"].casefold() and c["event"].casefold()=="hurricane ian"]
    results = []
    for side,old in (("before",700),("after",699)):
        src = case[side]
        raw = (raw_dir/(src["accession"]+".htm")).read_bytes()
        if sha256(raw).hexdigest() != src["sha256"]:
            raise ValueError("Unexpected original filing")
        ob, = reader.locate(raw,case["event"],src)
        ev = ob["evidence"]
        doc = original(raw)
        verify_observation(doc,ob)
        if "excludes recovery under cat bond" not in ob["measure"]:
            raise ValueError("Lost the recovery qualifier")
        # Note paths come from actual returned observations, independently of fixture IDs or table numbers.
        component = "note_prior_years" if side=="before" else "note_ceded"
        printed = ob["rounding"]["components_and_total"]
        if not all(p["display_increment_usd"] == 10**6 and p["decimals"] == -6 for p in printed):
            raise ValueError("Incorrect rounding precision for a published component")
        cases = [
            ("original",raw,old),
            ("change the named event loss",edited(raw,ev["amount"],changed_text(f"\u0024{old} million","$688 million")),688),
            ("wrong current accident year",edited(raw,ev["table_year"],changed_text("2022","2020")),None),
            ("wrong incurred column",edited(raw,ev["incurred"],changed_text("Incurred","Paid")),None),
            ("operating aggregate moves outside net statement",edited(raw,ev["operating_total"],
                lambda n:as_line(n,"7,200")),None),
            ("net loss note component moves outside the full rounding interval",edited(raw,ev[component],
                replace_fact("12" if side=="before" else "995")),None),
            ("competing note amounts in the same context",edited(raw,ev[component],duplicate_fact),None),
            ("replace group scope with a segment heading",edited(raw,ev["operating_scope"],
                lambda n:as_line(n,"Insurance Segment")),None),
        ]
        for description,data,expected in cases:
            observations = reader.locate(data,case["event"],src)
            actual = [r["usd"] for r in observations]
            wanted = [] if expected is None else [expected*1_000_000]
            if actual != wanted:
                raise ValueError((side,description,actual,wanted))
            results.append({"side":side,"trial":description,"usd":actual})
        rename = raw.replace(b"Ian",b"Zed")
        dubbed, = reader.locate(rename,"Hurricane Zed",src)
        if dubbed["usd"] != old*1_000_000:
            raise ValueError("Event recognition depends on original storm name")
        results.append({"side":side,"trial":"fully rename the development storm","usd":[dubbed["usd"]]})
    return results


class CssLines(unittest.TestCase):
    def test_require_absolute_px_coordinates(self):
        for style in ["left:3px;top:17px", "position:relative;left:3px;top:17px", "position:absolute;left:3%;top:17px"]:
            self.assertIsNone(reader.position(html.fromstring(f'<div style="{style}">1</div>')))
        self.assertEqual(reader.position(html.fromstring('<div style="position:absolute;left:3.5px;top:17px">1</div>')),
                         (3.5,17.0))

    def test_incomplete_or_dimensioned_context(self):
        specimen = b"<html><body><div style='position:absolute;left:100px;top:12px'>Hurricane Iris ($70 million)</div></body></html>"
        source = {"url":"https://www.sec.gov/Archives/edgar/data/72/file.htm","report_date":"2022-12-31","form":"10-K"}
        self.assertEqual(reader.locate(specimen,"Hurricane Iris",source),[])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest",type=Path)
    parser.add_argument("--raw-dir",type=Path)
    args = parser.parse_args()
    if args.manifest or args.raw_dir:
        if not (args.manifest and args.raw_dir):
            parser.error("Pass both --manifest and --raw-dir")
        print(json.dumps(audit(json.loads(args.manifest.read_bytes()),args.raw_dir),indent=2))
    else:
        unittest.main(argv=[sys.argv[0]])
