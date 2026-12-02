import argparse
import json
from pathlib import Path
import unittest

from as_of import available, instant


class AvailabilityTests(unittest.TestCase):
    records = json.loads(Path(__file__).with_name("records.json").read_bytes())["records"]

    def test_advance_appears_at_acceptance(self):
        before = available(self.records, instant("2021-02-26T21:53:17Z"))
        exact = available(self.records, instant("2021-02-26T16:53:18-05:00"))
        self.assertEqual(len(before), 1)
        self.assertEqual([o["amount_usd"] for o in before[0]["observations"]], [0, 50_600_000])
        self.assertEqual(len(exact), 2)
        self.assertEqual(exact[-1]["observations"][0]["amount_usd"], 47_500_000)

    def test_no_lookahead_and_no_implicit_local_time(self):
        self.assertEqual(available(self.records, instant("2020-08-27T23:59:59Z")), [])
        with self.assertRaises(argparse.ArgumentTypeError):
            instant("2020-08-27")


if __name__ == "__main__":
    unittest.main()
