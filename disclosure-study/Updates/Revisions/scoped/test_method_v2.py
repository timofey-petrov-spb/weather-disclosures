"""Known-source and synthetic tests for scoped comparable loss amounts."""

import json
from pathlib import Path
import unittest

from method_v2 import compare_pair


ROOT = Path(__file__).resolve().parents[1]
NET = "$20 million of estimated net losses related to Hurricane Sona."


def pair(before, after, before_scope="", after_scope=""):
    return {"id": "synthetic", "event": "Hurricane Sona", "issuer": "Example Insurance",
            "before": {"text": before, "scope_context": before_scope, "accepted_at_utc": "2023-10-12T10:00:00Z"},
            "after": {"text": after, "scope_context": after_scope, "accepted_at_utc": "2023-11-12T10:00:00Z"}}


class ScopedRevisionsTest(unittest.TestCase):
    def spans(self, case, evidence):
        if "within" in evidence:
            src = case[evidence["within"]]
            if isinstance(src, dict):
                src = src["text"]
            self.assertEqual(src[evidence["start"]:evidence["end"]], evidence["quote"])
        for value in evidence.values():
            if isinstance(value, dict):
                self.spans(case, value)

    def assert_comparable(self, case, status, expected):
        result = compare_pair(case)
        self.assertEqual((result["status"], result["delta_usd"]), (status, expected))
        for side in ("before", "after"):
            source = result[f"{side}_evidence"]
            self.assertTrue(source["comparable_scope"]["proof"]["quote"])
            self.spans(case[side], source)
        return result

    def test_explicit_name_supports_net_components_across_reports(self):
        left = NET.replace("estimated net losses", "net losses")
        right = NET.replace("20 million", "18 million")
        result = self.assert_comparable(pair(left, right, "Coastal Insurance segment", "Coastal Insurance segment"), "revised", -2_000_000)
        for side in ("before", "after"):
            evidence = result[f"{side}_evidence"]
            self.assertEqual(evidence["comparable_scope"]["key"], "coastal insurance segment")
            self.assertEqual(evidence["net_definition"]["kind"], "as_reported_net")

    def test_different_segments_and_issuer_scope_go_to_review(self):
        later = NET.replace("20 million", "18 million")
        for before_scope, after_scope in (("Coastal Insurance segment", "Inland Insurance segment"),
                                          ("Coastal Insurance segment", "for all insurance lines"),
                                          ("Coastal Insurance segment", ""),
                                          ("", "")):
            with self.subTest(before_scope=before_scope, after_scope=after_scope):
                self.assertEqual(compare_pair(pair(NET, later, before_scope, after_scope))["status"], "review")

    def test_earnings_context_separates_annual_total_from_storm_component(self):
        a = "Net income (loss) and Adjusted EBITDA include " + NET
        b = "Net income (loss) and Adjusted EBITDA for the year ended December 31 were $800 million and include " + NET
        result = self.assert_comparable(pair(a, b), "repeated", 0)
        self.assertEqual(result["after_usd"], 20_000_000)
        self.assertEqual(result["after_evidence"]["comparable_scope"]["kind"], "same_reported_earnings_measures")
        self.assertEqual(compare_pair(pair(a, b.replace("and Adjusted EBITDA", "")))["status"], "review")

    def test_joint_partial_period_and_range_candidates_are_withheld(self):
        for text in (
            NET.replace("related to", "primarily related to"),
            NET.replace("Sona.", "Sona and a hailstorm."),
            NET.replace("$20 million", "$20 million to $30 million"),
            NET.replace("Sona.", "Sona during the quarter."),
            NET.replace("estimated net losses", "estimated net income"),
        ):
            with self.subTest(text=text):
                self.assertEqual(compare_pair(pair(NET, text, "Coastal Insurance segment", "Coastal Insurance segment"))["status"], "review")

    def test_different_net_definitions_are_not_merged(self):
        after = NET.replace("Sona.", "Sona after reinsurance recoveries.")
        self.assertEqual(compare_pair(pair(NET, after, "Coastal Insurance segment", "Coastal Insurance segment"))["status"], "review")
        result = self.assert_comparable(pair(after, after, "Coastal Insurance segment", "Coastal Insurance segment"), "repeated", 0)
        self.assertEqual(result["after_evidence"]["net_definition"]["kind"], "net_of_reinsurance")

    def test_ambiguity_when_both_segments_have_reported_updates(self):
        first = NET.replace("Sona.", "Sona in the Coastal Insurance segment.")
        second = NET.replace("20", "30").replace("Sona.", "Sona in the Inland Insurance segment.")
        self.assertEqual(compare_pair(pair(first + " " + second, first + " " + second))["status"], "review")

    def test_known_development_and_original_panel_replay(self):
        for name in ("development", "holdout"):
            directory = ROOT / name
            sources = json.loads((directory / "source-pack.json").read_bytes())
            refs = json.loads((directory / "reference.json").read_bytes())
            needs_full = set()
            if name == "holdout":
                crosscheck = json.loads((directory / "second-review.json").read_bytes())
                needs_full = {row["id"] for row in crosscheck["items"] if row["requires_full_context"]}
            for case, ref in zip(sources, refs, strict=True):
                expected = "review" if case["id"] in needs_full else ref["status"]
                actual = compare_pair(case)
                self.assertEqual(actual["status"], expected, case["id"])
                if expected != "review":
                    for field in ("id", "basis", "before_usd", "after_usd"):
                        self.assertEqual(actual[field], ref[field], case["id"])
                    for side in ("before", "after"):
                        self.spans(case[side], actual[f"{side}_evidence"])


if __name__ == "__main__":
    unittest.main()
