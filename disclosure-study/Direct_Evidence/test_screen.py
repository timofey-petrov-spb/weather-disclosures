import unittest

from screen import direct_quote


class DirectQuoteTests(unittest.TestCase):
    def evaluate(self, text, metric="financial_loss", amount=8_000_000):
        case = {"event": "Hurricane Finch", "text": text,
                "proposed": {"lower_usd": amount, "upper_usd": amount, "metric": metric}}
        _, quote = direct_quote(case)
        if quote:
            self.assertEqual(text[quote["start"]:quote["end"]], quote["text"])
        return quote is not None

    def test_explicit_cause_in_both_directions(self):
        self.assertTrue(self.evaluate("Hurricane Finch caused $8 million of losses."))
        self.assertTrue(self.evaluate("We recognized losses of $8 million due to Super Storm Finch."))

    def test_extra_driver(self):
        self.assertFalse(self.evaluate("Losses of $8 million were due to Hurricane Finch and a fire."))
        self.assertFalse(self.evaluate("Due to Hurricane Finch our plant closed, while an asset sale caused a loss of $8 million."))

    def test_excerpt_gap_nor_adjacency_establish_cause(self):
        self.assertFalse(self.evaluate("Due to Hurricane Finch […] losses reached $8 million."))
        self.assertFalse(self.evaluate("After Hurricane Finch, we recorded an $8 million loss."))

    def test_non_target_role_or_wrong_amount(self):
        self.assertFalse(self.evaluate("Hurricane Finch reduced sales by $8 million."))
        self.assertFalse(self.evaluate("Hurricane Finch caused $18 million of losses."))

    def test_currency_and_granularity(self):
        self.assertFalse(self.evaluate("Hurricane Finch caused CAD $8 million of losses."))
        self.assertFalse(self.evaluate("Hurricane Finch caused losses of $8 million, including $2 million for repairs."))

    def test_contiguous_quote_and_decimal(self):
        self.assertTrue(self.evaluate("Other business.  We recorded a $8.5 million loss attributable to Hurricane Finch.", amount=8_500_000))


if __name__ == "__main__":
    unittest.main()
