from pathlib import Path
import sys
import unittest

from lxml import html

sys.path.insert(0, str(Path(__file__).resolve().parent))
import narrative


CURRENCY = "All currency amounts in this report are in U.S. dollars."
SCOPE = "References to we and our mean the holding company together with its subsidiaries."
QUARTER = ("In the quarter ended September 30, 2008, we incurred net losses and loss adjustment expenses "
           "of $28 million. Losses in the third quarter of 2008 included $34.0 million from hurricane Ike, "
           "$3.4 million from hurricane Gustav and $1 million from other losses.")
ANNUAL = ("Losses incurred in the year ended December 31, 2008 were predominantly due to Hurricane Ike and "
          "Hurricane Gustav. The net amount recorded for hurricane Ike was $42 million.")
HEADING = "This table reconciles incurred losses and loss adjustment expenses for the years indicated."


def document(*blocks):
    return ("<html><body>" + "".join("<p>" + text + "</p>" for text in blocks) + "</body></html>").encode()


def rows(raw, end="2008-09-30", event="Hurricane Ike"):
    return narrative.locate(raw, event, {"report_date": end})


class NarrativeTests(unittest.TestCase):
    def test_scoped_per_event_sentence_keeps_current_quarter_and_magnitude(self):
        raw = document(CURRENCY, SCOPE, QUARTER)
        ike, = rows(raw)
        gustav, = rows(raw, event="Hurricane Gustav")
        self.assertEqual((ike["usd"], gustav["usd"]), (34000000, 3400000))
        self.assertEqual((ike["measure"], ike["basis"], ike["period_start"], ike["period_end"]),
                         ("reported_loss_and_loss_expenses", "net", "2008-07-01", "2008-09-30"))
        tree = html.fromstring(raw)
        for anchor in ike["evidence"].values():
            node, = tree.xpath(anchor["xpath"])
            self.assertEqual(narrative.visible(node)[anchor["start"]:anchor["end"]], anchor["text"])

    def test_annual_needs_loss_definition_and_separate_net_claim(self):
        actual, = rows(document(CURRENCY, SCOPE, HEADING, ANNUAL), "2008-12-31")
        self.assertEqual((actual["usd"], actual["basis"], actual["period_start"]), (42000000, "net", "2008-01-01"))
        self.assertEqual(rows(document(CURRENCY, SCOPE, ANNUAL), "2008-12-31"), [])
        self.assertEqual(rows(document(CURRENCY, SCOPE, HEADING, ANNUAL.replace("net amount", "amount")), "2008-12-31"), [])

    def test_rejects_baskets_ranges_and_prior_year(self):
        for phrase in ("$34 million from hurricane Ike and Gustav",
                       "$34 million from hurricane Ike, hurricane Gustav and windstorms",
                       "between $24 million and $34 million from hurricane Ike",
                       "more than $34 million from hurricane Ike",
                       "-$34 million from hurricane Ike"):
            with self.subTest(phrase=phrase):
                self.assertEqual(rows(document(CURRENCY, SCOPE, QUARTER.replace("$34.0 million from hurricane Ike", phrase))), [])
        self.assertEqual(rows(document(CURRENCY, SCOPE, QUARTER.replace("third quarter of 2008", "third quarter of 2007"))), [])

    def test_unsupported_scope_currency_and_measure_are_withheld(self):
        examples = [document(CURRENCY, QUARTER), document(CURRENCY, SCOPE, "Florida Division", QUARTER),
                    document(CURRENCY, SCOPE, QUARTER.replace("Losses in", "Industry losses in")),
                    document(CURRENCY, SCOPE, QUARTER.replace("$34.0", "CAD $34.0")), document(SCOPE, QUARTER),
                    document(CURRENCY, SCOPE, QUARTER.replace("included $34.0", "included recoveries of $34.0"))]
        for raw in examples:
            with self.subTest(raw=raw):
                self.assertEqual(rows(raw), [])

    def test_annual_keeps_distinct_claims_and_rejects_unsupported_units(self):
        raw = document(CURRENCY, SCOPE, HEADING, ANNUAL, ANNUAL.replace("$42", "$43"))
        self.assertEqual([r["usd"] for r in rows(raw, "2008-12-31")], [42000000, 43000000])
        for bad in ("$42 per share", "$42%", "$42mn", "$42 to $43 million", "$42 after tax"):
            with self.subTest(bad=bad):
                self.assertEqual(rows(document(CURRENCY, SCOPE, HEADING, ANNUAL.replace("$42 million", bad)), "2008-12-31"), [])

    def test_explicit_dollar_thousands_and_other_named_hurricane(self):
        changed = QUARTER.replace("$34.0 million", "USD 34 thousand").replace("Ike", "Ida")
        actual, = rows(document(SCOPE, changed), event="Hurricane Ida")
        self.assertEqual(actual["usd"], 34000)

    def test_denial_scenario_and_trailing_scope_override(self):
        for claim in ("Contrary to reports, we cannot confirm that the net amount recorded for hurricane Ike was $42 million.",
                      "If the net amount recorded for hurricane Ike was $42 million, our earnings would fall.",
                      "The net amount recorded for hurricane Ike was $42 million before reinsurance.",
                      "The net amount recorded for hurricane Ike was $42 million for the Florida segment."):
            revised = ANNUAL[:ANNUAL.index("The net amount")] + claim
            with self.subTest(claim=claim):
                self.assertEqual(rows(document(CURRENCY, SCOPE, HEADING, revised), "2008-12-31"), [])


if __name__ == "__main__":
    unittest.main()
