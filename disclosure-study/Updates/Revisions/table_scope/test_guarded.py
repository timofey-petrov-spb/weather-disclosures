from copy import deepcopy
import unittest

import guarded
from replay import OLD, augmented, load
import table_method


class TableGuardTests(unittest.TestCase):
    def setUp(self):
        self.pairs = load(OLD / "source-pack.json")
        self.cincinnati = augmented(self.pairs)[1]

    def regression(self, pair, expected_reason):
        self.assertEqual(table_method.compare_pair(pair)["status"], "revised")
        result = guarded.compare_pair(pair)
        self.assertEqual((result["status"], result["reason"]), ("review", expected_reason))
        for field in ("basis", "before_evidence", "after_evidence", "before_usd", "after_usd", "delta_usd"):
            self.assertIsNone(result[field])

    def test_different_regions_in_same_storm(self):
        self.cincinnati["before"]["event_anchor"] = "Midwest (Helene)"
        self.cincinnati["after"]["event_anchor"] = "South (Helene)"
        self.regression(self.cincinnati, "event_row_footprints_differ")

    def test_annual_reference_in_quarter_only_or_negated_description(self):
        for description in ("Fourth quarter of each of the past two calendar years",
                            "These are fiscal years and do not correspond to calendar years.",
                            "Only catastrophe development for the past two calendar years"):
            with self.subTest(description=description):
                pair = deepcopy(self.cincinnati)
                pair["after"]["period_definition"] = description
                self.regression(pair, "unconfirmed_full_calendar_year_definition")

    def test_known_comparisons_and_withheld_cases_are_preserved(self):
        cases = self.pairs + augmented(self.pairs)
        for name in ("development", "holdout"):
            cases.extend(load(OLD.parents[1] / name / "source-pack.json"))
        for pair in cases:
            with self.subTest(id=pair["id"]):
                self.assertEqual(guarded.compare_pair(pair), table_method.compare_pair(pair))

    def test_same_region_and_explicit_calendar_year_remain_comparable(self):
        self.cincinnati["after"]["period_definition"] = "for the past two calendar years"
        self.cincinnati["after"]["event_anchor"] = "MIDWEST,  SOUTH (HELENE)"
        self.assertEqual(guarded.compare_pair(self.cincinnati)["delta_usd"], 55_000_000)


if __name__ == "__main__":
    unittest.main()
