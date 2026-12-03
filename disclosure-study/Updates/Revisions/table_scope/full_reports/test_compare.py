import unittest

from compare import choose


def filing(sequence, issuer, end, accepted):
    accession = f"0000001000-20-{sequence:06d}"
    return {"accession": accession, "report_date": end, "accepted_at_utc": accepted,
            "url": f"https://www.sec.gov/Archives/edgar/data/{issuer}/{accession.replace('-', '')}/report.htm"}


def observation(amount, start, end, **overrides):
    return {"event": "Hurricane Example", "basis": "gross", "measure": "incurred_loss",
            "entity_scope": "property and casualty", "footprint": "whole business",
            "period_start": start, "period_end": end, "usd": amount, **overrides}


class CompareTests(unittest.TestCase):
    def setUp(self):
        self.pair = {"id": "test", "event": "Hurricane Example",
                     "before": filing(1, 1000, "2020-09-30", "2020-11-02T18:00:00Z"),
                     "after": filing(2, 1000, "2020-12-31", "2021-02-20T18:00:00Z")}
        self.a = observation(46, "2020-01-01", "2020-09-30")
        self.b = observation(41, "2020-01-01", "2020-12-31")

    def test_select_longest_current_window_regardless_of_duplicate_or_column_order(self):
        short = {**self.a, "period_start": "2020-07-01", "usd": 12}
        prior = {**self.b, "period_start": "2019-01-01", "period_end": "2019-12-31", "usd": 5}
        for rows in ([short, self.a, self.a], [self.a, short, self.a]):
            result = choose(self.pair, rows, [prior, self.b])
            self.assertEqual((result["status"], result["before_usd"], result["delta_usd"]), ("revised", 46, -5))

    def test_require_matched_period_issuer_storm_and_scope(self):
        for wrong in ({"period_start": "2020-10-01"}, {"footprint": "only east"},
                      {"period_end": "2019-12-31", "period_start": "2019-01-01"}, {"basis": "net"},
                      {"event": "Hurricane Other"}, {"measure": "premiums"}):
            with self.subTest(wrong=wrong):
                pred = choose(self.pair, [self.a], [{**self.b, **wrong}])
                self.assertEqual((pred["status"], pred["after_usd"]), ("review", None))
        pair = {**self.pair, "after": filing(2, 2000, "2020-12-31", "2021-02-20T18:00:00Z")}
        self.assertEqual(choose(pair, [self.a], [self.b])["status"], "review")

    def test_conflicting_amounts_in_one_window_or_two_different_measures(self):
        conflict = {**self.b, "usd": 123}
        self.assertEqual(choose(self.pair, [self.a], [self.b, conflict])["status"], "review")
        self.assertEqual(choose(self.pair, [self.a, {**self.a, "basis": "net"}],
                                [self.b, {**self.b, "basis": "net"}])["status"], "review")

    def test_repeated_loss_and_missing_or_future_evidence(self):
        self.assertEqual(choose(self.pair, [self.a], [{**self.b, "usd": 46}])["status"], "repeated")
        self.assertEqual(choose(self.pair, [self.a], [])["status"], "review")
        later = {**self.b, "period_end": "2021-12-31"}
        self.assertIsNone(choose(self.pair, [self.a], [later])["delta_usd"])


if __name__ == "__main__":
    unittest.main()
