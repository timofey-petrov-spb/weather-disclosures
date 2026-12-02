"""Synthetic checks for operational semantics and net financial effects."""

import unittest

from extract_context_v3 import extract
from pilot import validate


class OperatingStateTest(unittest.TestCase):
    def run_excerpt(self, excerpt):
        record, reason, spans = extract({"event": "Hurricane Sona", "text": excerpt})
        self.assertTrue(validate(record, excerpt))
        for span in spans:
            self.assertEqual(span["text"], excerpt[span["start"]:span["end"]])
        return record, reason, spans

    def test_net_cash_flow_is_not_a_reimbursement(self):
        record, reason, _ = self.run_excerpt(
            "We estimate a $7m operating cash flow impact from Hurricane Sona, net of expected insurance recoveries."
        )
        self.assertEqual(reason, "primary_measure_before_insurance_offset")
        self.assertEqual(record["metric"], "financial_impact")
        self.assertEqual(record["lower_usd"], 7_000_000)
        record, _, _ = self.run_excerpt("We received $7m of insurance proceeds from Hurricane Sona, net of the policy deductible.")
        self.assertEqual(record["metric"], "insurance_recovery")

    def test_planned_shutoff_reported_as_completed(self):
        excerpt = "Company announcement on the effects of Hurricane Sona\n[…]\nBoth plants were shut down as planned due to the storm."
        record, reason, spans = self.run_excerpt(excerpt)
        self.assertEqual(reason, "observed_operations_anchored_context")
        self.assertEqual(len(spans), 2)
        self.assertEqual(record["kind"], "operational")
        record, _, _ = self.run_excerpt(excerpt.replace("were shut down as planned", "were expected to be shut down"))
        self.assertNotEqual(record["action"], "extract")

    def test_company_output_decrease_vs_industry_decrease(self):
        clause = "production was reduced by 1,650 MWh due to Hurricane Sona."
        record, _, _ = self.run_excerpt("Our " + clause)
        self.assertEqual(record["kind"], "operational")
        self.assertIsNone(record["lower_usd"])
        record, _, _ = self.run_excerpt("Industry-wide " + clause)
        self.assertNotEqual(record["action"], "extract")

    def test_negated_moot_and_unrelated_shutdowns(self):
        for clause in (
            "Our plant was not closed due to Hurricane Sona.",
            "A shutdown of the facility due to Hurricane Sona was canceled.",
            "Our plant was closed for routine maintenance unrelated to Hurricane Sona.",
        ):
            with self.subTest(clause=clause):
                record, _, _ = self.run_excerpt(clause)
                self.assertNotEqual(record["action"], "extract")

    def test_delivery_delay_is_observed_even_if_closing_was_scheduled(self):
        excerpt = "Hurricane Sona\nDeliveries of 14 homes scheduled to close this month were postponed."
        record, _, _ = self.run_excerpt(excerpt)
        self.assertEqual(record["kind"], "operational")

    def test_upper_bound_is_not_extracted_as_exact_loss(self):
        record, _, _ = self.run_excerpt("We incurred up to $9m of restoration costs due to Hurricane Sona.")
        self.assertEqual(record["action"], "review")

    def test_nearest_event_anchor_wins(self):
        excerpt = "Impact of Hurricane Sona\nImpact of Hurricane Jora\nOur facility was closed due to the storm."
        record, _, _ = self.run_excerpt(excerpt)
        self.assertNotEqual(record["action"], "extract")


if __name__ == "__main__":
    unittest.main()
