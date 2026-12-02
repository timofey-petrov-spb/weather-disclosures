"""Synthetic cases for literal comparison and unambiguous numeric changes."""

import unittest

from changes import compare_blocks


class ChangeTrackingTest(unittest.TestCase):
    def compare(self, previous, current):
        results = compare_blocks(previous, current)
        self.assertEqual(len(results), len(current))
        for i, record in enumerate(results):
            self.assertEqual(record["current"]["block_index"], i)
            for entry in [record, *record["number_changes"]]:
                for side, texts in (("previous", previous), ("current", current)):
                    evidence = entry[side]
                    if evidence:
                        source = texts[evidence["block_index"]]
                        self.assertEqual(source[evidence["start"]:evidence["end"]], evidence["text"])
        return results

    def test_first_observation_differs_from_empty_prior_filing(self):
        current = ["Hurricane Iris caused measurable asset damage."]
        first = self.compare(None, current)[0]
        self.assertEqual(first["type"], "first_seen")
        self.assertIsNone(first["previous"])
        self.assertEqual(self.compare([], current)[0]["type"], "new_text")

    def test_repeated_text_after_whitespace(self):
        text = "Hurricane Iris led to $6.5 million in gross restoration costs."
        results = self.compare(["Other subject.", text], [text.replace("led to", "led\n\u00a0to")])
        self.assertEqual(results[0]["type"], "repeated_text")
        self.assertEqual(results[0]["previous"]["block_index"], 1)
        self.assertEqual(results[0]["number_changes"], [])

    def test_only_changed_range_endpoint_is_reported(self):
        previous = ["We estimate Hurricane Iris restoration costs at $2.1 to $2.6 billion."]
        current = [previous[0].replace("2.6", "2.5")]
        delta = self.compare(previous, current)[0]
        self.assertEqual(delta["type"], "number_changed")
        self.assertEqual(len(delta["number_changes"]), 1)
        self.assertEqual(delta["number_changes"][0]["previous"]["text"], "2.6")
        self.assertEqual(delta["number_changes"][0]["current"]["text"], "2.5")

    def test_currency_scale_and_accounting_basis_are_never_masked(self):
        previous = ["Hurricane Iris produced an estimated gross property loss of US$12m."]
        for current in (
            previous[0].replace("12m", "20 thousand"),
            previous[0].replace("US$12m", "C$18m"),
            previous[0].replace("gross", "net"),
            previous[0].replace("property loss", "insurance recovery"),
            previous[0].replace("estimated", "recorded"),
        ):
            with self.subTest(current=current):
                result = self.compare(previous, [current])[0]
                self.assertEqual(result["type"], "new_text")
                self.assertIsNone(result["previous"])

    def test_report_period_and_dates_are_never_masked(self):
        previous = ["The Hurricane Iris expense was $10m for the three months ended September 30, 2022."]
        for current in (
            previous[0].replace("30, 2022", "30, 2023"),
            previous[0].replace("three months ended September 30, 2022", "year ended December 31, 2022"),
            previous[0].replace("30, 2022", "30, 2023").replace("$10m", "$12m"),
        ):
            with self.subTest(current=current):
                self.assertEqual(self.compare(previous, [current])[0]["type"], "new_text")

    def test_distinct_baselines_make_a_number_frame_ambiguous(self):
        template = "Reported Hurricane Iris restoration expenses were ${value}m."
        values = [template.format(value=value) for value in (8, 10, 12)]
        results = self.compare(values[:2], values[2:])
        self.assertEqual(results[0]["type"], "new_text")
        self.assertEqual(results[0]["reason"], "ambiguous_number_frame")
        results = self.compare(values[:1], values[:2])
        self.assertEqual([result["type"] for result in results], ["repeated_text", "new_text"])

    def test_reformatting_is_not_a_value_change(self):
        prev = ["The amount paid in relation to Hurricane Iris was USD 1,000."]
        current = [prev[0].replace("1,000", "1000")]
        result = self.compare(prev, current)[0]
        self.assertEqual(result["type"], "new_text")
        self.assertEqual(result["reason"], "different_numeric_format_same_values")

    def test_operating_count_and_rate_types_are_supported(self):
        prev = ["Hurricane Iris left 120,000 customers without power.", "The share changed by 2 percentage points due to Hurricane Iris."]
        current = [prev[0].replace("120,000", "100,000"), prev[1].replace("2 percentage", "3 percentage")]
        results = self.compare(prev, current)
        self.assertEqual([r["type"] for r in results], ["number_changed", "number_changed"])

    def test_no_change_claim_for_unlabelled_number_or_missing_block(self):
        prev = ["Hurricane Iris | repairs | 12 | 2024"]
        result = self.compare(prev, [prev[0].replace("12", "15")])[0]
        self.assertEqual(result["type"], "new_text")
        self.assertEqual(self.compare(prev, []), [])


if __name__ == "__main__":
    unittest.main()
