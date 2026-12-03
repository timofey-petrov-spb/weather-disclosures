import copy
import json
from pathlib import Path
import unittest

from table_method import compare_pair


HERE = Path(__file__).resolve().parent
PAIRS = json.loads((HERE.parent / "scoped/holdout/source-pack.json").read_bytes())


class TableReading(unittest.TestCase):
    def test_signed_expense_cell_and_units(self):
        prediction = compare_pair(PAIRS[0])
        self.assertEqual((prediction["status"], prediction["before_usd"], prediction["delta_usd"]),
                         ("revised", 181065000, 36702000))
        self.assertEqual(prediction["before_evidence"]["quote"], "(181,065)")
        self.assertEqual(prediction["after_evidence"]["reported_window"], ["2024-01-01", "2024-12-31"])

    def test_renamed_event_and_different_scale(self):
        pair = copy.deepcopy(PAIRS[0])
        pair["event"] = "Hurricane Example"
        for side in (pair["before"], pair["after"]):
            side["event_anchor"] = side["column_context"] = pair["event"]
        pair["before"]["text"] = "(12,400)"
        pair["after"].update(text="(12.4)", unit_context="(in millions)")
        self.assertEqual(compare_pair(pair)["status"], "repeated")

    def test_exclude_scope_sign_measure_units_period_and_storm_swaps(self):
        for changes in ({"event_anchor": "Hurricane Milton"}, {"column_context": "Hurricane Milton"},
                        {"column_context": "Hurricane Helene and Milton"}, {"scope_context": "paid net claims"},
                        {"scope_context": "reinstatement premiums"}, {"scope_context": "net benefit"},
                        {"entity_scope_context": "Property segment"}, {"text": "217,767"},
                        {"unit_context": "(in thousands except per share)"}, {"unit_context": ""},
                        {"currency_context": "CAD"}, {"text": "(2,17,767)"},
                        {"text": "20–30"}, {"period_context": "three months ended December 31, 2024"},
                        {"period_context": "Year ended December 31, 2023"}, {"period_context": ""},
                        {"period_context": "Year ended December 31, 2026"}, {"net": "ignored", "text": "—"},
                        {"url":"https://www.sec.gov/Archives/edgar/data/991/012/other.htm"}):
            with self.subTest(changes=changes):
                pair = copy.deepcopy(PAIRS[0])
                pair["after"].update(changes)
                self.assertEqual(compare_pair(pair)["status"], "review")

    def test_total_and_missing_context(self):
        pair = copy.deepcopy(PAIRS[1])
        self.assertEqual(compare_pair(pair)["status"], "review")
        pair["before"]["year_context"] = "2024"
        pair["after"].update(year_context="2024", period_definition="past two calendar years",
                             entity_scope_context="Consolidated Property Casualty Insurance Results")
        self.assertEqual(compare_pair(pair)["delta_usd"], 55000000)
        for changes in ({"text": "(233)"}, {"column_context": "Commercial lines"}, {"event_anchor": "All catastrophes"},
                        {"scope_context": "Gross Catastrophe Losses"}, {"event_anchor": "Midwest (Helene and Milton)"},
                        {"period_definition": ""}, {"year_context": ""}, {"entity_scope_context": ""},
                        {"entity_scope_context": "commercial segment"}):
            with self.subTest(changes=changes):
                altered = copy.deepcopy(pair)
                altered["after"].update(changes)
                self.assertEqual(compare_pair(altered)["status"], "review")

    def test_prose_still_agrees_with_frozen_v2(self):
        import method_v2
        for pair in PAIRS[2:]:
            self.assertEqual(compare_pair(pair), method_v2.compare_pair(pair))

    def test_permutation_does_not_change_results(self):
        expected = {p["id"]: compare_pair(p) for p in PAIRS}
        self.assertEqual({p["id"]: compare_pair(p) for p in reversed(PAIRS)}, expected)


if __name__ == "__main__":
    unittest.main()
