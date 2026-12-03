import unittest
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from as_of import HERE, load, replay


class TimingTest(unittest.TestCase):
    def test_one_second_before_and_at_acceptance(self):
        rows = load(HERE / "filings.json")
        seen = []
        def read(row):
            seen.append(row["accession"])
            return []
        result = replay("2009-02-27T19:10:09Z", list(reversed(rows)), read)
        self.assertEqual(len(result), 4)
        self.assertEqual(seen, [r["accession"] for r in rows[:4]])
        self.assertEqual([r["cik"] for r in result if r["decision"]], ["1171500"])
        result = replay("2009-02-27T19:10:10Z", rows, read)
        self.assertEqual(result[-1]["decision"]["id"], "IKE1348259-1")
        self.assertEqual(result[-1]["prior_accession"], rows[2]["accession"])

    def test_empty_before_first_and_exclusive_cutoff(self):
        rows = load(HERE / "filings.json")
        self.assertEqual(replay("2008-10-30T16:02:59Z", rows, self.fail), [])
        with self.assertRaises(ValueError):
            replay("2009-04-01T00:00:00Z", rows, self.fail)
