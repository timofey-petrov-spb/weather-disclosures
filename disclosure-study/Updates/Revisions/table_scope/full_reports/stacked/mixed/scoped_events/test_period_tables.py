from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import tables
from compare import choose


def meta(annual):
    acc = "0000000001-20-00000" + ("2" if annual else "1")
    return {"form": "10-K" if annual else "10-Q", "report_date": "2020-12-31" if annual else "2020-09-30",
            "accession": acc, "url": f"https://www.sec.gov/Archives/edgar/data/1/{acc.replace('-', '')}/report.htm",
            "accepted_at_utc": "2021-02-13T10:00:00Z" if annual else "2020-11-02T10:00:00Z"}


PAIR = {"id": "T", "before": meta(False), "after": meta(True), "event": "Hurricane Iris"}
NOTE = ("We established reserves for the events in the following table. "
        "The losses shown are net of a $4.6 million recovery (separate from the $2.3 million ILW Swap recovery) "
        "associated with Hurricane Iris through the Coastal Retrocessional Agreement.")
SIMPLE = ("<p>Our consolidated catastrophe losses by event are shown in the following table.</p><table>"
          "<tr><th>Event</th><th>Reporting period</th><th>Net losses and LAE (USD in thousands)</th></tr>"
          "<tr><td>Hurricane Iris</td><td>Year ended December 31, 2020</td><td>13.2</td></tr></table>")


def wide(annual):
    year = "Year Ended December 31, 2020"
    if annual:
        return ("<p>" + NOTE + "</p><table><tr><th>Event Date</th><th>Event</th><th>Loss and LAE</th>"
                "<th>Event Date</th><th>Event</th><th>Loss and LAE</th></tr><tr><td></td>"
                "<td>(USD in millions)</td><td>" + year + "</td><td></td><td>(USD in millions)</td>"
                "<td>Year Ended December 31, 2019</td></tr><tr><td>August 2020</td><td>Hurricane Iris</td>"
                "<td>10.9</td><td>May 2019</td><td>Hurricane Fiona</td><td>21.5</td></tr></table>")
    return ("<p>" + NOTE + "</p><table><tr><th>Event Date</th><th>Event</th><th colspan='2'>Loss and LAE</th></tr>"
            "<tr><td></td><td>(USD in millions)</td><td>Three Months Ended September 30, 2020</td>"
            "<td>Nine Months Ended September 30, 2020</td></tr><tr><td>August 2020</td><td>Hurricane Iris</td>"
            "<td>7.1</td><td>10.3</td></tr></table>")


def observations(doc, side):
    return tables.locate(doc.encode(), PAIR["event"], PAIR[side])


def decision(a, b):
    return choose(PAIR, observations(a, "before"), observations(b, "after"))


class PeriodTables(unittest.TestCase):
    def test_multi_event_and_multi_period_alignment(self):
        a, b = wide(False), wide(True)
        d = decision(a, b)
        self.assertEqual((d["before_usd"], d["after_usd"], d["delta_usd"]), (10300000, 10900000, 600000))
        self.assertIn("coastal retrocessional agreement", d["before"]["measure"])
        self.assertIn("excluding ilw swap", d["before"]["measure"])
        self.assertEqual(d["before"]["period_start"], "2020-01-01")
        self.assertEqual(d["after"]["evidence"]["amount"]["text"], "10.9")
        self.assertEqual(decision(a, b.replace("21.5", "99.5"))["delta_usd"], 600000)
        self.assertEqual(decision(a.replace("7.1", "70.1"), b)["delta_usd"], 600000)

    def test_cross_document_scope_and_vintage(self):
        base, annual = wide(False), wide(True)
        for old, new in (("Coastal Retrocessional Agreement", "Bay Retrocessional Agreement"),
                         ("ILW Swap", "Fee Refund"), ("net of a $4.6 million", "net of all reinsurance rather than a"),
                         ("associated with Hurricane Iris", "associated with Hurricane Iris and Fiona"),
                         ("associated with Hurricane Iris", "associated with Hurricane Fiona"),
                         ("August 2020", "August 2019"), ("August 2020", "January 2021"),
                         ("$2.3 million ILW Swap recovery", "$2.3 million in other expenses"),
                         ("(USD in millions)", "(CAD in millions)"), ("Year Ended December 31, 2020", "Year Ended December 31, 2019"),
                         ("10.9</td>", "(10.9)</td>"), ("<table>", "<table style='display: none'>")):
            with self.subTest(new=new):
                self.assertEqual(decision(base, annual.replace(old, new))["status"], "review")

    def test_no_release_on_conflicting_duplicate(self):
        a, b = wide(False), wide(True)
        self.assertEqual(decision(a, b + b.replace(">10.9<", ">11.1<"))["status"], "review")

    def test_long_form_table_and_reporting_currency(self):
        row, = observations(SIMPLE, "after")
        self.assertEqual(row["usd"], 13200)
        self.assertEqual(row["period_start"], "2020-01-01")
        for changed in (SIMPLE.replace("Hurricane Iris", "Iris (2020)"), SIMPLE.replace("USD in thousands", "Thousands of U.S. dollars")):
            self.assertEqual(observations(changed, "after")[0]["usd"], 13200)
        for old, new in (("USD in thousands", "in thousands"), ("Net losses", "Losses"),
                         ("Net losses and LAE", "Net loss ratio"), ("2020</td>", "2019</td>"),
                         ("Hurricane Iris", "Hurricanes Iris and Fiona")):
            with self.subTest(new=new):
                self.assertEqual(observations(SIMPLE.replace(old, new), "after"), [])
        self.assertEqual(observations("<p>All currency amounts are in U.S. dollars.</p>" +
                                    SIMPLE.replace("USD in thousands", "in thousands"), "after")[0]["usd"], 13200)

    def test_two_years_under_annual_header(self):
        doc = ("<p>The following table shows our consolidated losses by event.</p><table>"
               "<tr><th>Event</th><th colspan='2'>Gross loss and LAE (USD in millions)</th></tr>"
               "<tr><td></td><th colspan='2'>Years ended December 31</th></tr>"
               "<tr><td></td><th>2019</th><th>2020</th></tr>"
               "<tr><td>Hurricane Iris</td><td>6.1</td><td>6.3</td></tr></table>")
        row, = observations(doc, "after")
        self.assertEqual((row["basis"], row["usd"]), ("gross", 6300000))
        self.assertEqual(observations(doc.replace("Years ended December 31", "Policy inception"), "after"), [])
        self.assertEqual(observations(doc.replace("our consolidated losses", "the Company's industry estimates"), "after"), [])

    def test_caption_can_supply_single_period_and_basis(self):
        doc = ("<table><caption>Our consolidated catastrophe losses, net of reinsurance, for the year ended "
               "December 31, 2020 (USD in millions).</caption><tr><th>Event</th><th>Loss and LAE</th></tr>"
               "<tr><td>Hurricane Iris</td><td>72.9</td></tr></table>")
        row, = observations(doc, "after")
        self.assertEqual((row["basis"], row["usd"]), ("net", 72900000))
        self.assertEqual(observations(doc.replace("net of reinsurance", "net of taxes"), "after"), [])
        self.assertEqual(observations(doc.replace("year ended December 31, 2020", "year ended December 31, 2019"), "after"), [])


if __name__ == "__main__":
    unittest.main()
