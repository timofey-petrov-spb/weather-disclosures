"""Synthetic cases for coordination and separate monetary ownership."""

import unittest

from check import check, run


class JointAttributionTest(unittest.TestCase):
    def check_amount(self, text, amount):
        candidate = {"metric": "revenue_impact", "lower_usd": amount, "upper_usd": amount}
        row = {"id": "X", "event": "Hurricane Sona", "text": text, "proposed": candidate}
        result = next(run([row]))
        self.assertEqual(result["needs_review"], check(row, candidate)[0])
        for span in result["source_spans"]:
            self.assertEqual(text[span["start"]:span["end"]], span["text"])
        return result

    def test_joint_causes_share_one_revenue_decline(self):
        text = "Revenue declined $42 million due to Hurricane Sona reducing throughput and new import duties."
        result = self.check_amount(text, 42_000_000)
        self.assertTrue(result["needs_review"])
        self.assertEqual(result["reason"], "mixed_causes_without_storm_allocation")

    def test_causes_can_precede_the_single_amount(self):
        text = "A labor strike and Hurricane Sona jointly caused $17 million in additional expenses."
        self.assertTrue(self.check_amount(text, 17_000_000)["needs_review"])

    def test_driver_in_separate_item_does_not_veto_storm_amount(self):
        text = "We recorded a $5m decline due to Hurricane Sona and a $7m decline caused by tariffs."
        self.assertFalse(self.check_amount(text, 5_000_000)["needs_review"])
        wrong = self.check_amount(text, 7_000_000)
        self.assertTrue(wrong["needs_review"])
        self.assertEqual(wrong["reason"], "amount_attributed_to_other_driver")

    def test_total_is_separate_from_itemized_storm_component(self):
        text = "The $12m decline comprised $5m due to Hurricane Sona and $7m due to tariffs."
        self.assertTrue(self.check_amount(text, 12_000_000)["needs_review"])
        self.assertFalse(self.check_amount(text, 5_000_000)["needs_review"])

    def test_mixed_causes_may_be_on_two_following_lines(self):
        text = "Revenues declined $20m\n[…]\nattributable to Hurricane Sona reducing harvest yields\nand to lower demand."
        result = self.check_amount(text, 20_000_000)
        self.assertTrue(result["needs_review"])
        self.assertEqual(len(result["source_spans"]), 3)

    def test_referential_qualification_after_full_sentence(self):
        text = "Operating revenues fell $13m.\nThis decline was driven by Hurricane Sona and supplier outages."
        self.assertTrue(self.check_amount(text, 13_000_000)["needs_review"])

    def test_ordinary_storm_disclosure_survives_adjacent_unrelated_news(self):
        text = "Repairs cost $8m due to Hurricane Sona and the flooding it caused. Tariffs rose later in the year."
        result = self.check_amount(text, 8_000_000)
        self.assertFalse(result["needs_review"])
        self.assertEqual(result["reason"], "no_joint_cause_objection")

    def test_partial_attribution_without_a_component(self):
        text = "Operating income declined $3m due in part to Hurricane Sona."
        self.assertTrue(self.check_amount(text, 3_000_000)["needs_review"])


if __name__ == "__main__":
    unittest.main()
