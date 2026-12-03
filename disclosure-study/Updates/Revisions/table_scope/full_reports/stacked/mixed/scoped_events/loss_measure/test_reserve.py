"""Exercise the reconciliation chain on a second vocabulary/example and on optional original SEC filings."""
import argparse
import json
from pathlib import Path
import re
import sys
import unittest

from lxml import html

import reserve

ARCHIVE = None
SCOPE = Path(__file__).resolve().parents[1]
META = {"report_date": "2023-09-30", "form": "10-Q", "url": "https://www.sec.gov/Archives/edgar/data/72/fixture.htm"}
STORM = "Hurricane Orion"


def fact(name, text, ctx="c", sign=""):
    return (f'<ix:nonfraction name="{name}" contextref="{ctx}" unitref="money" '
            f'scale="3" sign="{sign}">{text}</ix:nonfraction>').replace(' sign=""','')


def row(label, value):
    return f"<tr><td>{label}</td><td>{value}</td></tr>"


def fixture():
    statement = ("<p>Consolidated statements of operations</p><table>" +
                 row("Incurred losses and loss adjustment expenses",fact(reserve.NET,"84,220")) + "</table>")
    note = ("<table>" + row("Less reinsurance recoverables on unpaid losses", "700") +
            row("Net reserves beginning of period","8,000") + row("Current year",fact(reserve.CURRENT,"84,240")) +
            row("Prior years",fact(reserve.PRIOR,"20",sign="-")) +
            row("Total incurred losses and LAE",fact(reserve.RESERVE,"84,220")) +
            row("Net reserves end of period","8,770") + "</table>")
    return ("""<html><body><xbrli:context id="c"><xbrli:entity><xbrli:identifier>0000000072</xbrli:identifier>
    </xbrli:entity><xbrli:period><xbrli:startdate>2023-01-01</xbrli:startdate>
    <xbrli:enddate>2023-09-30</xbrli:enddate></xbrli:period></xbrli:context>
    <xbrli:unit id="money"><xbrli:measure>iso4217:USD</xbrli:measure></xbrli:unit>""" + statement + note + """
    <p>Summary of consolidated results of operations.</p><p>Our incurred losses and LAE for the periods below.</p>
    <table><tr><td></td><td colspan="3">Nine Months Ended September 30,</td></tr>
    <tr><td></td><td>Current</td><td>Total</td><td>Ratio</td></tr>
    <tr><td>(Dollars in millions)</td><td>Year</td><td>Incurred</td><td>%</td></tr>
    <tr><td>2023</td></tr><tr><td>Catastrophes</td><td>28.0</td><td>27.0</td><td>14.1</td></tr>
    <tr><td>Total</td><td>84.2</td><td>84.2</td><td>44.2</td></tr></table>
    <p>Our current year catastrophe losses of $28.0 million for the nine months ended September 30, 2023
    related to Hurricane Orion ($10.0 million) and Hurricane Beta ($18.0 million).</p></body></html>""").encode()


def read(data, source=META, event=STORM):
    return reserve.locate(data,event,source)


class Reconciliation(unittest.TestCase):
    def test_independent_figures_and_named_storm(self):
        data = fixture()
        self.assertEqual([r["usd"] for r in read(data)],[10_000_000])
        self.assertEqual([r["usd"] for r in read(data,event="Hurricane Beta")],[18_000_000])
        self.assertEqual(read(data,event="Hurricane Cora"),[])

    def test_broken_note_or_reclassified_scope(self):
        data = fixture()
        for old,new in ((b'84,240',b'84,241'),
                        (b'Consolidated statements of operations',b'Insurance segment operations'),
                        (b'Net reserves beginning',b'Gross reserves beginning'),
                        (b'iso4217:USD',b'iso4217:CAD'),
                        (b'2023-01-01',b'2023-07-01'),
                        (b'</xbrli:identifier>',b'</xbrli:identifier><xbrli:segment>Business A</xbrli:segment>'),
                        (b'consolidated results of operations',b'Insurance division results'),
                        (b'>Current</td>',b'>Prior</td>'),
                        (b'28.0</td>',b'38.0</td>'),
                        (b'Dollars in millions',b'Dollars in thousands'),
                        (b'for the nine months ended',b'for the three months ended')):
            with self.subTest(old=old):
                self.assertEqual(read(data.replace(old,new)),[])

    def test_either_segment_paid_or_basket_is_not_a_net_event(self):
        data = fixture()
        for old,new in ((b'current year catastrophe losses',b'current year gross catastrophe losses'),
                        (b'Hurricane Orion ($10.0 million)',b'Hurricane Alpha and Hurricane Orion ($10.0 million)'),
                        (b'Hurricane Orion ($10.0 million)',b'Hurricane Orion (paid $10.0 million)'),
                        (b'Hurricane Orion ($10.0 million)',b'<span hidden>Hurricane Orion ($10.0 million)</span>'),
                        (b'Our incurred losses and LAE',b'Our gross premium volume')):
            with self.subTest(new=new):
                self.assertEqual(read(data.replace(old,new)),[])

    def test_contradictory_note_or_year(self):
        data = fixture()
        self.assertEqual(read(data.replace(b'>84,220</ix:nonfraction>',b'>84,221</ix:nonfraction>',1)),[])
        self.assertEqual(read(data.replace(b'<td>2023</td>',b'<td>2022</td>')),[])
        self.assertEqual(read(data,{**META,"url":"https://www.sec.gov/Archives/edgar/data/73/fixture.htm"}),[])


def resolve(doc, proof):
    path = re.sub(r"/([\w-]+:[\w-]+)",r"/*[name()='\1']",proof["xpath"])
    node, = doc.xpath(path)
    return node


def mutated(data, proof, replace):
    doc = html.fromstring(data,parser=html.HTMLParser(encoding="utf-8"))
    node = resolve(doc,proof)
    before = reserve.locator.visible(node)
    after = replace(before)
    if before == after:
        raise AssertionError("Mutation selected no text")
    for child in list(node):
        node.remove(child)
    node.text = after
    return html.tostring(doc,encoding="utf-8")


def controls(archive):
    case, = [c for c in json.loads((SCOPE/"new_issuers/source-pack.json").read_bytes()) if c["id"]=="EV05"]
    trials = []
    for side in ("before","after"):
        meta = case[side]
        data = (archive / (meta["accession"]+".htm")).read_bytes()
        from hashlib import sha256
        if sha256(data).hexdigest() != meta["sha256"]:
            raise ValueError("Unexpected source bytes")
        original, = read(data,meta,case["event"])
        ev = original["evidence"]
        expected = 463_000_000 if side == "before" else 460_000_000
        changes = [
            ("original", data, [expected]),
            ("change the named storm amount", mutated(data,ev["amount"],lambda txt:txt.replace(
                ev["amount"]["text"],"$418.0 million",1)), [418_000_000]),
            ("replace a neighboring storm amount", mutated(data,ev["amount"],lambda txt:txt.replace(
                "$285.0 million" if side=="before" else "$294.4 million","$254.1 million",1)), [expected]),
            ("break the current catastrophe subtotal", mutated(data,ev["current_catastrophes"],lambda _: "865.0"), []),
            ("break the incurred operating total", mutated(data,ev["operating_total"],lambda _: "4,002.1"), []),
            ("alter a component of the net note", mutated(data,ev["note_prior" if side=="before" else "note_ceded"],
                                                          lambda _: "243,110"), []),
            ("remove reported capture of the whole group", mutated(data,ev["operating_scope"],
                                                                   lambda _: "Insurance division"), []),
        ]
        for description,raw,wanted in changes:
            actual = [r["usd"] for r in read(raw,meta,case["event"])]
            if actual != wanted:
                raise AssertionError((side,description,actual,wanted))
            trials.append({"side":side,"accession":meta["accession"],"trial":description,"amounts_usd":actual})
    return trials


class Originals(unittest.TestCase):
    def test_raw_filings_and_perturbations(self):
        if ARCHIVE is None:
            self.skipTest("Pass --archive with the original SEC data")
        self.assertEqual(len(controls(ARCHIVE)),14)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive",type=Path)
    parser.add_argument("--controls",action="store_true",help="Print JSON for the archived original-file controls")
    args = parser.parse_args()
    ARCHIVE = args.archive
    if args.controls:
        if ARCHIVE is None:
            parser.error("--controls requires --archive")
        print(json.dumps(controls(ARCHIVE),indent=2))
    else:
        unittest.main(argv=[sys.argv[0]])
