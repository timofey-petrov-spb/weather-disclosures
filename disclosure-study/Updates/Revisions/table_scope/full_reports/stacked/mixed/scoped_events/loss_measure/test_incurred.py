"""Development tests for incurred-loss columns. Pass --archive to reopen the SEC originals."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import sys
import unittest

from lxml import html

from incurred import locate

HERE = Path(__file__).resolve().parent
ARCHIVE = None
Q = {"report_date": "2021-09-30", "form": "10-Q"}
BASE = """<html><body><p>The following table shows losses recorded by the Company.</p><table>
<tr><th></th><th colspan="2">Losses incurred / Unfavorable (Favorable) Prior Year Reserve Development</th>
<th>Estimated Ultimate Losses</th></tr>
<tr><th></th><th>Three Months Ended September 30,</th><th>Nine Months Ended September 30,</th><th>As of</th></tr>
<tr><th>USD in thousands, pre-tax and net of reinsurance (1)</th><th>2021</th><th>2021</th><th>September 30, 2021</th></tr>
<tr><th>2021</th></tr><tr><th>18 — Hurricane Iris</th><td>12</td><td>2,345</td><td>78</td></tr></table>
<p>(1) Amounts are reported pre-tax and net of recoveries under applicable reinsurance treaties, except for the
Regional Aggregate Treaty.</p></body></html>"""


def observations(text):
    return locate(text.encode("utf-8"), "Hurricane Iris", Q)


class IncurredColumns(unittest.TestCase):
    def test_select_current_ytd_and_preserve_footnote(self):
        row, = observations(BASE)
        self.assertEqual(row["usd"], 2_345_000)
        self.assertEqual(row["period_start"], "2021-01-01")
        self.assertEqual(row["period_end"], "2021-09-30")
        self.assertIn("regional aggregate treaty", row["measure"])
        self.assertTrue(row["evidence"]["amount"]["xpath"].endswith("/td[2]"))

    def test_signed_cumulative_cell_is_not_made_unsigned(self):
        for text in ["(2,345)", "-2,345", "−2,345", "2,345%", "n/a", "—"]:
            with self.subTest(text=text):
                self.assertEqual(observations(BASE.replace("2,345", text)), [])
        row, = observations(BASE.replace("2,345", "0"))
        self.assertEqual(row["usd"], 0)

    def test_currency_scale_and_exclusions(self):
        row, = observations(BASE.replace("thousands", "millions"))
        self.assertEqual(row["usd"], 2_345_000_000)
        for before, after in [("USD in", "CAD in"), ("USD in", "in"), ("net of recoveries", "gross of recoveries"),
                              ("(1) Amounts", "(2) Amounts"), ("net of reinsurance (1)", "net of reinsurance"),
                              ("recorded by the Company", "recorded by the Company's Life segment")]:
            with self.subTest(change=after):
                self.assertEqual(observations(BASE.replace(before, after)), [])
        base, = observations(BASE)
        alternate, = observations(BASE.replace("Regional Aggregate Treaty", "Special Property Treaty"))
        self.assertNotEqual(alternate["measure"], base["measure"])

    def test_accident_year_and_ambiguous_column(self):
        for before, after in [("<tr><th>2021</th></tr>", "<tr><th>2020</th></tr>"),
                              ("18 — Hurricane Iris", "Hurricanes Iris and Jo"),
                              ("Nine Months Ended September", "Nine Months Ended June"),
                              ("Losses incurred /", "Ultimate losses /"),
                              ("Nine Months Ended September", "Paid Losses Nine Months Ended September")]:
            with self.subTest(change=after):
                self.assertEqual(observations(BASE.replace(before, after)), [])

    def test_each_column_is_independent(self):
        row, = observations(BASE.replace("<td>78</td>", "<td>802</td>").replace("<td>12</td>", "<td>803</td>"))
        self.assertEqual(row["usd"], 2_345_000)
        row, = observations(BASE.replace("2,345", "10"))
        self.assertEqual(row["usd"], 10_000)


def set_cell(doc, xpath, replacement):
    cell, = doc.xpath(xpath)
    for child in list(cell):
        cell.remove(child)
    cell.text = replacement


class OriginalTables(unittest.TestCase):
    def test_originals_and_distractor_mutations(self):
        if ARCHIVE is None:
            self.skipTest("Pass --archive to check source-locked development originals")
        manifest = json.loads((HERE.parent / "new_issuers/source-pack.json").read_bytes())
        case, = [c for c in manifest if c["id"] == "EV04"]
        collision = json.loads((HERE.parent / "packet_test/measure-audit.json").read_bytes())["column_collision"]
        for side, expected in (("before", 425_000_000), ("after", 417_000_000)):
            source = case[side]
            raw = (ARCHIVE / (source["accession"] + ".htm")).read_bytes()
            self.assertEqual(sha256(raw).hexdigest(), source["sha256"])
            def run(data):
                row, = locate(data, case["event"], source)
                self.assertEqual(row["evidence"]["amount"]["xpath"], collision[side]["incurred"]["value"]["xpath"])
                return row
            original = run(raw)
            self.assertEqual(original["usd"], expected)
            self.assertIn("underlying property aggregate catastrophe", original["measure"])
            self.assertIn("pre-tax", original["measure"])
            for repair, value in (("estimated_ultimate", "901"), ("other_period_incurred", "902"), ("incurred", "318")):
                if repair not in collision[side]:
                    continue
                with self.subTest(side=side, target=repair):
                    doc = html.fromstring(raw, parser=html.HTMLParser(encoding="utf-8"))
                    path = collision[side][repair]["value"]["xpath"]
                    set_cell(doc, path, value)
                    changed = run(html.tostring(doc, encoding="utf-8"))
                    self.assertEqual(changed["usd"], 318_000_000 if repair == "incurred" else expected)
                    self.assertEqual(changed["measure"], original["measure"])
            for proof, replacement in (("reinsurance_note", "(1) Amounts are gross of reinsurance."),
                                       ("measure", "Estimated ultimate losses"),
                                       ("accident_year", "2016"),
                                       ("amount", "(318)")):
                with self.subTest(side=side, must_withhold=proof):
                    doc = html.fromstring(raw, parser=html.HTMLParser(encoding="utf-8"))
                    set_cell(doc, original["evidence"][proof]["xpath"], replacement)
                    self.assertEqual(locate(html.tostring(doc, encoding="utf-8"), case["event"], source), [])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path)
    ARCHIVE = parser.parse_args().archive
    unittest.main(argv=[sys.argv[0]])
