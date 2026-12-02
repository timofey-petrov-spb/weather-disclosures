"""Synthetic checks for event correspondence, table units and operational counts."""

import unittest

from extract_context import extract, money_terms
from pilot import validate


class ContextExtractionTest(unittest.TestCase):
    def run_excerpt(self, excerpt, event="Hurricane Sona"):
        record, reason, spans = extract({"event": event, "text": excerpt})
        self.assertTrue(validate(record, excerpt))
        for span in spans:
            self.assertEqual(span["text"], excerpt[span["start"]:span["end"]])
        return record, reason

    def test_explicit_respectively_maps_each_range(self):
        excerpt = (
            "Estimated costs to restore service\nHurricane Jora and Hurricane Sona\n"
            "[…]\n$50 to $60 million and $2.1 to $2.5 billion, respectively"
        )
        record, reason = self.run_excerpt(excerpt)
        self.assertEqual(reason, "ordered_storm_amounts")
        self.assertEqual((record["lower_usd"], record["upper_usd"]), (2_100_000_000, 2_500_000_000))
        record, reason = self.run_excerpt(excerpt, "Hurricane Jora")
        self.assertEqual((record["lower_usd"], record["upper_usd"]), (50_000_000, 60_000_000))
        record, _ = self.run_excerpt(excerpt.replace(", respectively", ""))
        self.assertEqual(record["action"], "review")

    def test_table_inherits_currency_and_unit_from_same_column(self):
        excerpt = "(in thousands)\nOrdinary capex | $ 110\n[…]\nRestoration costs for Hurricane Sona | 78"
        record, reason = self.run_excerpt(excerpt)
        self.assertEqual(reason, "table_column_currency_and_scale")
        self.assertEqual(record["lower_usd"], 78_000)
        record, _ = self.run_excerpt(excerpt.replace("$ 110", "110"))
        self.assertEqual(record["action"], "review")
        record, _ = self.run_excerpt(excerpt.replace("| 78", "| 78 | 43"))
        self.assertEqual(record["action"], "review")

    def test_short_currency_from_prior_metric_heading(self):
        record, _ = self.run_excerpt("Revenue declined\n$7m negative impact related to Hurricane Sona")
        self.assertEqual(record["metric"], "revenue_impact")
        self.assertEqual(record["lower_usd"], 7_000_000)
        self.assertEqual(list(money_terms("$9unrelated")), [])

    def test_customer_outages_are_operational(self):
        record, reason = self.run_excerpt("Hurricane Sona left roughly 15,400 customers without power.")
        self.assertEqual(reason, "operational_impact")
        self.assertEqual(record["kind"], "operational")
        self.assertIsNone(record["lower_usd"])

    def test_damage_threshold_and_temporal_proximity_are_not_losses(self):
        for excerpt in (
            "Plaintiffs seek damages of $8m resulting from Hurricane Sona.",
            "After Hurricane Sona, the issuer purchased an unrelated asset for $8m.",
            "Hurricane Sona passed offshore. An unrelated acquisition cost $8m.",
            "Management recorded no damage, reducing the reserve by $8m, after Hurricane Sona.",
        ):
            with self.subTest(excerpt=excerpt):
                record, _ = self.run_excerpt(excerpt)
                self.assertNotEqual(record["action"], "extract")


if __name__ == "__main__":
    unittest.main()
