"""Attribution, reporting windows, contradictory repeats and recovery of the original evidence."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import sys
import unittest

from lxml import html

from prose import locate

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2]))
from compare import choose


META = {"form": "10-K", "report_date": "2023-12-31"}
TABLE = "The following table summarizes our results:"
PERIOD = "in the year ended December 31, 2023"
OLD_PERIOD = "in the year ended December 31, 2022"
CURRENT = "$6.15 million of net catastrophe losses related to Hurricane Alice " + PERIOD
PAST = "$6.15 million of net catastrophe losses related to Hurricane Beth " + OLD_PERIOD


def document(*paragraphs, currency=True):
    unit = "<p>All currency amounts are in U.S. dollars.</p>" if currency else ""
    return ("<html><body>" + unit + "".join("<p>" + p + "</p>" for p in paragraphs) + "</body></html>").encode()


class AttributedLossTests(unittest.TestCase):
    def test_equal_comparators_and_changed_comparator_keep_both_bindings(self):
        for other in (PAST, PAST.replace("$6.15 million", "$92 million")):
            data = document(TABLE, "(3) Accident year loss ratio excluding " + CURRENT + " and " + other + ".")
            fact, = locate(data, "Hurricane Alice", META)
            self.assertEqual((fact["usd"], fact["basis"], fact["period_start"]), (6150000, "net", "2023-01-01"))
            self.assertEqual(locate(data, "Hurricane Beth", META), [])
            root = html.fromstring(data)
            for span in fact["evidence"].values():
                node, = root.xpath(span["xpath"])
                text = " ".join(node.text_content().split())
                self.assertEqual(text[span["start"]:span["end"]], span["text"])

    def test_reversed_sentence_order_and_target_amount_change(self):
        current = CURRENT.replace("$6.15 million", "$7.25 million")
        data = document(TABLE, "(3) Accident year loss ratio excluding " + PAST + " and " + current + ".")
        fact, = locate(data, "Hurricane Alice", META)
        self.assertEqual(fact["usd"], 7250000)

    def test_other_sentence_forms(self):
        choices = (
            "For the year ended December 31, 2023, our net catastrophe losses from Hurricane Alice were $2.9 million.",
            "The Company recorded $2.9 million (1.3 points) of net catastrophe losses for Hurricane Alice " + PERIOD + ".",
            "On a consolidated basis, Hurricane Alice caused $2.9 million in net losses " + PERIOD + ".",
            "Our gross catastrophe losses from Hurricane Alice were US$2.9 million in 2023.",
        )
        for phrase in choices:
            with self.subTest(phrase=phrase):
                hit, = locate(document(phrase), "Hurricane Alice", META)
                self.assertEqual(hit["usd"], 2900000)

    def test_loss_excluding_reinsurance_and_adjacent_period(self):
        phrase = ("In the quarter ended September 30, 2023, we incurred losses from several policies. "
                  "Our gross catastrophe losses from Hurricane Alice were $2.9 million.")
        q = {"form": "10-Q", "report_date": "2023-09-30"}
        fact, = locate(document(phrase), "Hurricane Alice", q)
        self.assertEqual((fact["period_start"], fact["basis"]), ("2023-07-01", "gross"))
        net = "In the quarter ended September 30, 2023, the Company had losses from Hurricane Alice of $2.9 million, net of applicable reinsurance recoveries."
        fact, = locate(document(net), "Hurricane Alice", q)
        self.assertEqual(fact["basis"], "net")

    def test_recent_dated_heading_and_explicit_reporting_currency(self):
        phrase = "Our net catastrophe losses from Hurricane Alice were US$2.9 million."
        fact, = locate(document("Year ended December 31, 2023", phrase, currency=False), "Hurricane Alice", META)
        self.assertEqual(fact["evidence"]["period"]["text"].casefold(), "year ended december 31, 2023")
        self.assertEqual(locate(document("Year ended December 31, 2022", phrase, currency=False), "Hurricane Alice", META), [])

    def test_unscoped_segment_foreign_and_unsupported_claims(self):
        for phrase in (
            "The Company could have experienced " + CURRENT,
            "The Company recorded " + CURRENT.replace("$6.15 million", "up to $6.15 million"),
            "The Company recorded " + CURRENT.replace("$6.15 million", "CAD $6.15 million"),
            "The Company recorded " + CURRENT.replace("losses related", "losses and recoveries related"),
            "The Company recorded " + CURRENT.replace("Hurricane Alice", "Hurricane Alice and wildfires"),
            "The Company recorded " + CURRENT.replace("Hurricane Alice", "Hurricane Alice and Hurricane Beth"),
            "The Company recorded " + CURRENT.replace("losses related", "losses in a division related"),
            "The Company recorded " + CURRENT.replace("net catastrophe losses", "premiums"),
            "The Company recorded " + CURRENT.replace("net catastrophe losses", "net catastrophe losses before reinsurance"),
            "The Company recorded " + CURRENT.replace("net catastrophe losses", "losses"),
        ):
            with self.subTest(phrase=phrase):
                self.assertEqual(locate(document(phrase), "Hurricane Alice", META), [])
        duplicate = "(1) Accident year loss ratio excluding " + CURRENT + "."
        self.assertEqual(locate(document(TABLE, "Segment results", duplicate), "Hurricane Alice", META), [])
        self.assertEqual(locate(document(duplicate), "Hurricane Alice", META), [])
        self.assertEqual(locate(document("The Company recorded " + CURRENT, currency=False), "Hurricane Alice", META), [])


def verify_originals(directory):
    """Count protected/reassigned dollar values on actual SEC originals; retain dates and neighboring bills."""
    cases = json.loads((HERE.parent / "transfer/source-pack.json").read_bytes())
    pair, = [c for c in cases if c["id"] == "MX03"]
    raw = {}
    for side in ("before", "after"):
        meta = pair[side]
        raw[side] = (directory / (meta["accession"] + ".htm")).read_bytes()
        if sha256(raw[side]).hexdigest() != meta["sha256"]:
            raise ValueError("Original has changed")
    early, late = (locate(raw[side], pair["event"], pair[side]) for side in ("before", "after"))
    assert choose(pair, early, late)["status"] == "repeated"
    assert not locate(raw["after"], "Hurricane Ida", pair["after"])
    changes = [
        (b"$5.0 million of net catastrophe losses related to Hurricane Ida in the year",
         b"$9.0 million of net catastrophe losses related to Hurricane Ida in the year", 5000000),
        (b"$5.0 million of net catastrophe losses related to Hurricane Ian in the year",
         b"$7.5 million of net catastrophe losses related to Hurricane Ian in the year", 7500000),
        (b"$5.0 million of net catastrophe losses related to Hurricane Ian in the year",
         b"$5.0 million of net catastrophe losses related to Hurricane Lee in the year", None),
    ]
    for old, new, expected in changes:
        if old not in raw["after"]:
            raise ValueError("Perturbation could not locate its original anchor")
        late = locate(raw["after"].replace(old, new), pair["event"], pair["after"])
        actual = choose(pair, early, late)
        assert actual["after_usd"] == expected, actual
        assert actual["delta_usd"] == (None if expected is None else expected - 5000000)


if __name__ == "__main__":
    if "--raw-dir" in sys.argv:
        p = argparse.ArgumentParser(description=__doc__)
        p.add_argument("--raw-dir", type=Path, required=True)
        verify_originals(p.parse_args().raw_dir)
        print("Verified same-dollar comparator, changed prior and current amounts, and reassigned annual event.")
    else:
        unittest.main()
