"""Synthetic and source-checked development regression tests for comparable losses."""

import json
from pathlib import Path
import unittest

from method import compare_pair


ROOT = Path(__file__).resolve().parent
EVENT = "Hurricane Sona"
BEFORE = "Our estimated total gross losses from Hurricane Sona were $64 million."


def pair(before=BEFORE, after=BEFORE, **after_fields):
    return {"id": "synthetic", "event": EVENT, "issuer": "Example Insurance",
            "before": {"text": before, "url": "https://example.com/earlier", "accepted_at_utc": "2023-10-12T10:00:00Z"},
            "after": {"text": after, "url": "https://example.com/later", "accepted_at_utc": "2023-11-12T10:00:00Z", **after_fields}}


class RevisionsTest(unittest.TestCase):
    def check_spans(self, row, result):
        for kind in ("before", "after"):
            ev = result[kind + "_evidence"]
            for part in (ev, ev.get("amount"), ev.get("event"), ev.get("unit"), ev.get("lae_evidence"), ev.get("scope")):
                if part:
                    source = row[kind][part["within"]]
                    context = source["text"] if isinstance(source, dict) else source
                    self.assertEqual(context[part["start"]:part["end"]], part["quote"])

    def test_explicit_million_and_annual_thousands_heading(self):
        row = pair(after=BEFORE.replace("64 million", "57,250"), unit_context="Amounts in thousands except per share data")
        result = compare_pair(row)
        self.assertEqual((result["status"], result["basis"], result["before_usd"], result["after_usd"], result["delta_usd"]),
                         ("revised", "gross", 64_000_000, 57_250_000, -6_750_000))
        self.assertEqual(result["after_evidence"]["unit"]["source"], "source_unit_heading")
        self.check_spans(row, result)

    def test_unscaled_number_without_heading_and_conflicting_headings(self):
        text = BEFORE.replace("64 million", "57,250")
        self.assertEqual(compare_pair(pair(after=text))["status"], "review")
        self.assertEqual(compare_pair(pair(after=text, unit_context="Amounts in thousands. Amounts in millions."))["status"], "review")

    def test_rounded_value_is_repeated_and_minor_differences_are_reviewed(self):
        a = BEFORE.replace("$64 million", "approximately $1 billion")
        b = a.replace("$1 billion", "$1,020 million")
        self.assertEqual(compare_pair(pair(a, a))["status"], "repeated")
        self.assertEqual(compare_pair(pair(a, b))["reason"], "difference_within_approximate_printed_precision")

    def test_gross_net_unambiguous_only_when_explicitly_requested(self):
        gross = BEFORE
        net = "Estimated net losses from Hurricane Sona were $30 million after reinsurance recoveries."
        row = pair(gross + " " + net, gross.replace("64", "60") + " " + net.replace("30", "28"))
        self.assertEqual(compare_pair(row)["status"], "review")
        self.assertEqual(compare_pair(row, target_basis="gross")["delta_usd"], -4_000_000)
        self.assertEqual(compare_pair(row, target_basis="net")["delta_usd"], -2_000_000)
        self.assertEqual(compare_pair(pair(gross, net))["status"], "review")

    def test_competing_gross_values_and_unrelated_anchors(self):
        row = pair(BEFORE + " " + BEFORE.replace("64", "65"), BEFORE.replace("64", "60"))
        self.assertEqual(compare_pair(row, target_basis="gross")["status"], "review")
        self.assertEqual(compare_pair(pair(after=BEFORE.replace("Sona", "Asa"), event_anchor=EVENT))["status"], "review")

    def test_exclude_period_paid_only_segment_pooled_and_wrong_laE_basis(self):
        for text in (
            BEFORE.replace("were", "for the year ended December 31 were"),
            "The gross losses paid for Hurricane Sona totaled $64 million.",
            "Our gross losses from Hurricane Sona that were paid totaled $64 million.",
            BEFORE.replace("Our estimated total", "For our Coastal segment, estimated"),
            BEFORE.replace("Sona", "Sona and Hurricane Asa"),
            BEFORE.replace("Sona", "Sona and Asa"),
            BEFORE.replace("were", "and LAE were"),
            "Gross losses from Hurricane Sona were governed by a policy limit of $64 million.",
            "Gross loss adjustment expenses due to Hurricane Sona were $64 million.",
        ):
            with self.subTest(text=text):
                self.assertEqual(compare_pair(pair(after=text))["status"], "review")

    def test_nested_components_keep_total_and_reconcile_laE_in_source(self):
        row = pair(BEFORE, "Gross losses and LAE from Hurricane Sona were estimated at $60 million for all lines, including $38 million for one unit and $22 million for the other.")
        row["before"]["component_context"] = "Gross loss estimates, including LAE, for divisions Oak and Elm were $40 million and $24 million, respectively."
        res = compare_pair(row)
        self.assertEqual((res["status"], res["after_usd"]), ("revised", 60_000_000))
        self.check_spans(row, res)
        row["before"]["component_context"] = row["before"]["component_context"].replace("24", "23")
        self.assertEqual(compare_pair(row)["status"], "review")

    def test_supplied_same_source_event_anchor_with_capacity_coda(self):
        text = "Current estimates for our gross ultimate loss are about $1 billion, well within our $3 billion reinsurance tower."
        row = pair(text, text, event_anchor=EVENT)
        row["before"]["event_anchor"] = EVENT
        result = compare_pair(row)
        self.assertEqual((result["status"], result["before_usd"], result["after_usd"]), ("repeated", 1_000_000_000, 1_000_000_000))
        self.check_spans(row, result)

    def test_wrong_temporal_direction_goes_to_review(self):
        row = pair(accepted_at_utc="2023-09-12T10:00:00Z")
        self.assertEqual(compare_pair(row)["reason"], "invalid_or_unordered_acceptance")

    def test_both_development_sources_reproduce(self):
        sources = json.loads((ROOT / "development" / "source-pack.json").read_bytes())
        references = json.loads((ROOT / "development" / "reference.json").read_bytes())
        for source, reference in zip(sources, references, strict=True):
            result = compare_pair(source)
            for key in ("id", "status", "basis", "before_usd", "after_usd"):
                self.assertEqual(result[key], reference[key], source["id"])
            self.check_spans(source, result)


if __name__ == "__main__":
    unittest.main()
