"""Synthetic checks for accounting roles and independently scoped impacts."""

import unittest

from extract_context_v2 import extract
from pilot import validate


class AccountingAndOperationsTest(unittest.TestCase):
    def run_excerpt(self, excerpt, event="Hurricane Sona"):
        record, reason, spans = extract({"event": event, "text": excerpt})
        self.assertTrue(validate(record, excerpt))
        for span in spans:
            self.assertEqual(span["text"], excerpt[span["start"]:span["end"]])
        return record, reason

    def test_covered_business_interruption_vs_lost_sales(self):
        for excerpt, label in (
            ("The company recognized $8m of revenue for covered business interruption related to Hurricane Sona.", "insurance_recovery"),
            ("Net sales decreased by $8m due to Hurricane Sona.", "revenue_impact"),
        ):
            with self.subTest(label=label):
                record, _ = self.run_excerpt(excerpt)
                self.assertEqual(record["metric"], label)
                self.assertEqual(record["lower_usd"], 8_000_000)

    def test_insurance_policy_limit_is_not_a_recovery(self):
        record, _ = self.run_excerpt("We may receive $8m in insurance proceeds related to Hurricane Sona.")
        self.assertEqual(record["action"], "review")

    def test_loss_net_of_insurance_inherits_note_units(self):
        excerpt = (
            "[IN THOUSANDS, EXCEPT SHARE/UNIT AND PER SHARE AMOUNTS]\nHurricane Sona\n"
            "We incurred a net loss after insurance recoveries of $3,150."
        )
        record, reason = self.run_excerpt(excerpt)
        self.assertEqual(reason, "note_units_and_financial_role")
        self.assertEqual(record["metric"], "financial_loss")
        self.assertEqual(record["lower_usd"], 3_150_000)
        record, _ = self.run_excerpt(excerpt.replace("Hurricane Sona\n", "Hurricane Sona\nNote 15. Depreciation\n"))
        self.assertNotEqual(record["action"], "extract")

    def test_separate_operating_days_vs_pooled_storms(self):
        excerpt = ("The company lost 40 operating days due to Hurricane Jora; "
                   "the Georgia properties lost 70 operating days due to Hurricane Sona.")
        record, _ = self.run_excerpt(excerpt)
        self.assertEqual(record["kind"], "operational")
        self.assertIn("70 operating days", record["evidence"])
        self.assertIsNone(record["lower_usd"])
        record, _ = self.run_excerpt("We lost 110 operating days due to Hurricanes Sona and Jora.")
        self.assertEqual(record["action"], "review")

    def test_deliveries_must_be_delayed(self):
        excerpt = "Hurricane Sona\nForty condominium deliveries were postponed."
        record, _ = self.run_excerpt(excerpt)
        self.assertEqual(record["metric"], "operational_disruption")
        record, _ = self.run_excerpt(excerpt.replace("postponed", "scheduled as planned"))
        self.assertEqual(record["action"], "ignore")

    def test_loss_table_net_total_requires_supported_column(self):
        excerpt = (
            "Hurricane Sona\nWe recognized an impairment loss, summarized below.\n"
            "(in millions) | Year ended December 31, 2021\n"
            "Insurance receivables | (25)\n| $ 6"
        )
        record, reason = self.run_excerpt(excerpt)
        self.assertEqual(reason, "standalone_loss_table_total")
        self.assertEqual(record["lower_usd"], 6_000_000)
        record, _ = self.run_excerpt(excerpt.replace("| (25)\n", "| 25\n"))
        self.assertNotEqual(record["action"], "extract")

    def test_quoting_a_per_unit_price_is_not_a_total_loss(self):
        for units in ("/day", " per KWh", " for each claim"):
            with self.subTest(units=units):
                record, _ = self.run_excerpt(f"Repair costs of $8{units} were due to Hurricane Sona.")
                self.assertEqual(record["action"], "review")


if __name__ == "__main__":
    unittest.main()
