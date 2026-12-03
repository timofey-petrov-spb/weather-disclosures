"""Run unit tests, or include both real Travelers filings with --archive DIR."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import sys
import unittest

from lxml import html

from column_evidence import inspect_row, view


HERE = Path(__file__).resolve().parent
SOURCES = json.loads((HERE / "new_issuers" / "source-pack.json").read_bytes())
TRAVELERS = next(case for case in SOURCES if case["issuer"] == "The Travelers Companies, Inc.")
ROWS = {"before": "/html/body/div[387]/table/tr[46]",
        "after": "/html/body/div[1077]/table/tr[41]"}
ARCHIVE = None
SNAPSHOT = HERE / "packet_test" / "travelers-columns.json"


def originals(archive):
    cases = {}
    for side, xpath in ROWS.items():
        source = TRAVELERS[side]
        raw = (archive / (source["accession"] + ".htm")).read_bytes()
        if sha256(raw).hexdigest() != source["sha256"]:
            raise ValueError(f"{side}: source hash differs from frozen manifest")
        cases[side] = raw
    return cases


def sample(archive):
    return {"scope": "Retrospective display of original headers for one analyst-selected "
                     "Travelers row in each filing. This is a source review aid.",
            "columns": "One-based inclusive HTML grid columns; blank cells occupy their original spans.",
            "filings": {side: {"source_url": TRAVELERS[side]["url"],
                               "accession": TRAVELERS[side]["accession"],
                               **view(raw, ROWS[side])}
                        for side, raw in originals(archive).items()}}


def by_cell(evidence):
    return {entry["xpath"]: entry for entry in evidence["values"]}


class ColumnEvidenceTest(unittest.TestCase):
    def test_rowspan_blank_and_signed_percentage(self):
        doc = html.fromstring("""<table><thead>
            <tr><th rowspan="2">Event</th><th colspan="2">Incurred losses</th>
            <th rowspan="2">Ultimate loss as of 2022</th></tr>
            <tr><th>2021</th><th>2022</th></tr></thead>
            <tbody><tr><td>Storm</td><td></td><td>(9.4%)</td><td>14</td></tr></tbody></table>""")
        out = inspect_row(doc, "//tbody/tr")
        self.assertEqual(out["header_selection"], "HTML thead")
        self.assertEqual([(c["first_column"], c["last_column"]) for c in out["blanks"]], [(2, 2)])
        ratio, ultimate = out["values"]
        self.assertEqual((ratio["first_column"], ratio["kind"]), (3, "percentage"))
        self.assertEqual([h["text"] for h in ratio["headers"]], ["Incurred losses", "2022"])
        self.assertEqual([h["text"] for h in ultimate["headers"]], ["Ultimate loss as of 2022"])
        self.assertEqual(doc.xpath("//tbody/tr/td[2]")[0].text, None)

    def test_manual_header_boundary_and_missing_values(self):
        doc = html.fromstring("""<table><tr><td>Description</td><td>2022</td><td>2021</td></tr>
            <tr><td>Cost A</td><td>5</td><td>9</td></tr>
            <tr><td>Cost B</td><td>n/a</td><td>—</td></tr></table>""")
        out = inspect_row(doc, "//tr[3]", 1)
        self.assertEqual([x["kind"] for x in out["values"]], ["missing", "missing"])
        self.assertEqual([[h["text"] for h in x["headers"]] for x in out["values"]], [["2022"], ["2021"]])
        self.assertEqual(out["header_rows"], [1])
        with self.assertRaises(ValueError):
            inspect_row(doc, "//tr")
        with self.assertRaises(ValueError):
            inspect_row(doc, "//tr[2]", 3)

    def test_repeated_header_requires_analyst_choice(self):
        doc = html.fromstring("""<table><tr><td>Event</td><td>2020</td></tr>
            <tr><td>Storm A</td><td>5</td></tr><tr><td>Event</td><td>2021</td></tr>
            <tr><td>Storm B</td><td>7</td></tr></table>""")
        with self.assertRaisesRegex(ValueError, "later column headers"):
            inspect_row(doc, "//tr[4]")
        out = inspect_row(doc, "//tr[4]", header_rows=1, header_start=3)
        self.assertEqual([h["text"] for h in out["values"][0]["headers"]], ["2021"])

    def test_actual_headings_and_independent_changes(self):
        if ARCHIVE is None:
            self.skipTest("Pass --archive to check the original EDGAR reports")
        output = sample(ARCHIVE)
        self.assertEqual(output, json.loads(SNAPSHOT.read_bytes()))
        for side, raw in originals(ARCHIVE).items():
            doc = html.fromstring(raw, parser=html.HTMLParser(encoding="utf-8"))
            path = ROWS[side]
            records = by_cell(output["filings"][side])
            incurred_index, ultimate_index = (8, 13) if side == "before" else (3, 10)
            incurred_path = f"{path}/td[{incurred_index}]"
            ultimate_path = f"{path}/td[{ultimate_index}]"
            incurred, ultimate = records[incurred_path], records[ultimate_path]
            printed = "425" if side == "before" else "417"
            self.assertEqual((incurred["text"], ultimate["text"]), (printed, printed))
            incurred_headers = [h["text"] for h in incurred["headers"]]
            ultimate_headers = [h["text"] for h in ultimate["headers"]]
            self.assertIn("Losses Incurred", incurred_headers[0])
            self.assertIn("Estimated Ultimate Losses", ultimate_headers[0])
            if side == "before":
                self.assertEqual(incurred_headers[1:], ["Nine Months Ended September 30,", "2021"])
                self.assertEqual(ultimate_headers[-1], "September 30, 2021")
                quarter = records[path + "/td[3]"]
                self.assertEqual(quarter["headers"][1]["text"], "Three Months Ended September 30,")
            else:
                self.assertIn("Year Ended December 31", incurred_headers[0])
                self.assertEqual([incurred_headers[-1], ultimate_headers[-1]], ["2021", "2021"])
            self.assertIn("net of reinsurance", output["filings"][side]["unit_notes"][0]["text"])

            # Change just the printed ultimate value inside the source TD.
            ultimate_node, = doc.xpath(ultimate_path)
            amount_node, = [e for e in ultimate_node.iter() if (e.text or "").strip() == printed]
            amount_node.text = amount_node.text.replace(printed, "901")
            changed = by_cell(inspect_row(doc, path))
            self.assertEqual(changed[ultimate_path]["text"], "901")
            self.assertEqual(changed[ultimate_path]["headers"], ultimate["headers"])
            self.assertEqual({k: v for k, v in changed.items() if k != ultimate_path},
                             {k: v for k, v in records.items() if k != ultimate_path})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, help="Directory holding accession.htm originals")
    parser.add_argument("--write-snapshot", action="store_true")
    args = parser.parse_args()
    ARCHIVE = args.archive
    if args.write_snapshot:
        if ARCHIVE is None:
            parser.error("--write-snapshot requires --archive")
        SNAPSHOT.write_bytes((json.dumps(sample(ARCHIVE), indent=2, ensure_ascii=False) + "\n").encode())
    unittest.main(argv=[sys.argv[0]])
