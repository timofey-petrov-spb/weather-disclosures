"""Verify the row-note cutoff separately from the prior frozen transfer test."""
import argparse
from hashlib import sha256
from pathlib import Path
import sys
import unittest

from lxml import html

from footnote import cutoff_note, locate

ARCHIVE = None
STATEMENT = "The amounts in the above table include only those losses incurred through September 30, 2022."
INTRO = "(3) Hurricane Iris was designated a catastrophe through October 4, 2022. "


class CutoffNote(unittest.TestCase):
    def evidence(self, notes):
        from datetime import date
        entries = [(html.fragment_fromstring("<p>" + n + "</p>"), n) for n in notes]
        return cutoff_note(entries, "3", "Hurricane Iris", date(2022, 9, 30))

    def test_company_cutoff_is_separate_from_external_event_date(self):
        proof = self.evidence([INTRO + STATEMENT])
        self.assertEqual(proof["loss_cutoff"]["text"], STATEMENT)
        self.assertEqual(proof["event_footnote"]["text"], INTRO + STATEMENT)

    def test_exact_note_storm_and_date(self):
        value = INTRO + STATEMENT
        for change in [value.replace("(3)", "(4)"), value.replace("Iris", "Dora"),
                       value.replace("September 30", "October 4"), value.replace("September 30", "June 30"),
                       value.replace("Hurricane Iris", "Hurricanes Iris and Dora"),
                       value.replace("Hurricane Iris", "Hurricane Iris and Hurricane Dora"),
                       value.replace("include only", "exclude"), value.replace("incurred", "paid"),
                       value.replace("the above table", "the industry"),
                       value + " The figure is net of a further recovery.",
                       "Hurricane Iris occurred on September 30, 2022."]:
            with self.subTest(change=change):
                self.assertIsNone(self.evidence([change]))
        self.assertIsNone(self.evidence([value, value]))


class OriginalQuarter(unittest.TestCase):
    def test_original_and_conflicting_notes(self):
        if ARCHIVE is None:
            self.skipTest("Pass --archive to reopen the exploratory original")
        raw = (ARCHIVE / "0000086312-22-000065.htm").read_bytes()
        self.assertEqual(sha256(raw).hexdigest(), "d7d8270b830d1052fa937e8628aa2f3fb61d329edce46713ea2cff0a75b61346")
        meta = {"report_date": "2022-09-30", "form": "10-Q"}
        def read(data):
            return locate(data, "Hurricane Ian", meta)
        obs, = read(raw)
        self.assertEqual(obs["usd"], 326_000_000)
        ev = obs["evidence"]
        self.assertEqual(ev["amount"]["xpath"], "/html/body/div[384]/table/tr[54]/td[8]")
        self.assertTrue(ev["event_row"]["text"].endswith("(2)"))
        for key in ("event_footnote", "loss_cutoff"):
            self.assertEqual(ev[key]["xpath"], "/html/body/div[388]")
        parser = html.HTMLParser(encoding="utf-8")
        for key, old, new in [("loss_cutoff","September 30","October 1"), ("event_footnote","Hurricane Ian","Hurricane Nicole"),
                              ("event_row","(2)","(5)"), ("event_footnote","(2)", "(3)"),
                              ("event_footnote","include only","exclude")]:
            with self.subTest(change=key + old):
                doc = html.fromstring(raw, parser=parser)
                node, = doc.xpath(ev[key]["xpath"])
                text = ev["event_footnote"]["text"] if key == "loss_cutoff" else ev[key]["text"]
                for child in list(node):
                    node.remove(child)
                node.text = text.replace(old, new)
                self.assertEqual(read(html.tostring(doc, encoding="utf-8")), [])


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--archive", type=Path)
    ARCHIVE = p.parse_args().archive
    unittest.main(argv=[sys.argv[0]])
