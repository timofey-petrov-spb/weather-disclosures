import contextlib
from io import StringIO
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from audit import locations, reachable
from early_hits import summary
from tracker import ROOT, as_time, build, fingerprint, load_manifest, main


class FilingReplayTests(unittest.TestCase):
    def test_strict_lower_and_inclusive_upper_preserve_prior(self):
        args = ["tracker.py", "--json", "--cik", "1400810", "--since", "2022-11-09T21:01:52Z",
                "--as-of", "2023-03-10T16:09:32-05:00"]
        output = StringIO()
        with patch.object(sys, "argv", args), contextlib.redirect_stdout(output):
            main()
        [record] = json.loads(output.getvalue())
        self.assertEqual(record["accession"], "0000950170-23-007271")
        self.assertEqual(record["previous_accession"], "0000950170-22-023815")

    def test_raw_leads_keep_issuers_and_immediately_preceding_report_separate(self):
        inputs = [("a1", "A", "Hurricane Ian caused damage."), ("b1", "B", "Hurricane Ian caused damage."),
                  ("a2", "A", "A later quarter."), ("a3", "A", "Hurricane Ian caused damage.")]
        rows = []
        with TemporaryDirectory() as tmp:
            for accession, cik, passage in inputs:
                raw = f"<html><div hidden>Hurricane Ian</div><p>{passage}</p></html>".encode()
                (Path(tmp) / (accession + ".htm")).write_bytes(raw)
                rows.append(dict(accession=accession, cik=cik, issuer=cik, form="10-Q", accepted_at_utc="",
                                 report_period="", url="file.htm", raw_html_sha256=fingerprint(raw)))
            reports, _ = build(rows, Path(tmp))
            self.assertEqual([r["lead"] for r in reports], [True, True, False, True])
            self.assertEqual(reports[1]["matches"][0]["type"], "first_seen")
            self.assertEqual(reports[-1]["matches"][0]["type"], "new_text")
            self.assertEqual(reports[-1]["previous_accession"], "a2")
            (Path(tmp) / "a1.htm").write_bytes(b"altered")
            with self.assertRaisesRegex(ValueError, "differs"):
                build(rows, Path(tmp))

    def test_quote_reach_respects_whole_span_and_all_occurrences(self):
        spans = locations(["UVE’s gross", "ultimate loss", "UVE's gross ultimate loss"], "UVE's gross ultimate loss")
        self.assertEqual(spans, [[0, 1], [2, 2]])
        self.assertFalse(reachable(spans[:1], [0], 0))
        self.assertTrue(reachable(spans, [0], 1))
        self.assertTrue(reachable(spans, [2], 0))
        self.assertEqual(locations(["$97 million"], "$970 million"), [])

    def test_early_comparison_keeps_exhibits_at_parent_acceptance(self):
        filings = json.loads((ROOT / "release-hits.json").read_bytes())
        inventory = json.loads((ROOT / "Early" / "inventory.json").read_bytes())
        by_issuer = {r["issuer"]: r for r in summary(filings, inventory)}
        self.assertIsNone(by_issuer["HCI"]["primary_only"]["first_hit_utc"])
        self.assertEqual(by_issuer["UVE"]["primary_and_exhibits"]["seconds_before_first_10q"], 1_898_292)
        first_by_cik = {}
        for r in load_manifest():
            first_by_cik.setdefault(r["cik"], as_time(r["accepted_at_utc"]))
        for r in filings:
            self.assertGreater(first_by_cik[r["cik"]], as_time(r["accepted_at_utc"]))


if __name__ == "__main__":
    unittest.main()
