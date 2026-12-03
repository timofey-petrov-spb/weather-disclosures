"""Synthetic tests for the frozen grouped-header candidate. SEC controls run separately."""
import unittest

from headings import locate


META = {"report_date": "2018-09-30", "form": "10-Q"}
STORM = "Hurricane Echo"


def filing(header, row, intro=None):
    if intro is None:
        intro = "The following table details our underwriting results for the third quarter of 2018."
    return (f"<html><body><p>{intro}</p><table>{header}{row}</table></body></html>").encode()


HEAD = """<tr><td colspan='3'>Dollars in thousands</td></tr>
<tr><td rowspan='2'>Event</td><td>Losses and Loss</td><td>Net Effect on Net</td></tr>
<tr><td>Settlement Expenses, Net of Reinsurance</td><td>Income</td></tr>"""
ROW = "<tr><td>Hurricane Echo</td><td>48</td><td>99</td></tr>"


class GroupedHeadings(unittest.TestCase):
    def test_multirow_coordinates_and_both_period_boundaries(self):
        hit, = locate(filing(HEAD, ROW), STORM, META)
        self.assertEqual((hit["usd"], hit["period_start"], hit["period_end"]),
                         (48_000, "2018-07-01", "2018-09-30"))
        proofs = hit["evidence"]
        self.assertEqual(proofs["column_part_1"]["text"], "Losses and Loss")
        self.assertEqual(proofs["column"]["text"], "Settlement Expenses, Net of Reinsurance")

    def test_incomplete_or_foreign_or_combined(self):
        for head, row in ((HEAD.replace("Settlement Expenses", "Premiums"), ROW),
                          (HEAD.replace("Dollars", "Canadian dollars"), ROW),
                          (HEAD.replace("Dollars in thousands", "Amounts"), ROW),
                          (HEAD, ROW.replace("Hurricane Echo", "Hurricanes Echo and Alpha")),
                          (HEAD, ROW.replace("Hurricane Echo", "Hurricane Echo (East)"))):
            with self.subTest(head=head, row=row):
                self.assertEqual(locate(filing(head, row), STORM, META), [])

    def test_parenthetical_and_split_signs(self):
        for row in (ROW.replace(">48<", ">(48)<"),
                    ROW.replace("<td>99</td>", "<td>)</td>"),
                    ROW.replace("<td>99</td>", "<td>%</td>")):
            with self.subTest(row=row):
                self.assertEqual(locate(filing(HEAD, row), STORM, META), [])

    def test_stale_or_local_or_adjacent_report(self):
        for intro in ("The following table details our underwriting results for the first quarter of 2018.",
                      "The following table details our underwriting results in Florida for the third quarter of 2018.",
                      "The following table details our financial results for the third quarter of 2018."
                      "</p><table><tr><td>Earlier information</td></tr></table><p>Unrelated information."):
            with self.subTest(intro=intro):
                self.assertEqual(locate(filing(HEAD, ROW, intro), STORM, META), [])

    def test_rounding_evidence_for_missing_unit(self):
        text = ("During the nine months ended September 30, 2018, the Company incurred losses related to "
                "Hurricanes Alpha and Echo of $3.8 million and $4.6 million, respectively, as detailed in the chart below.")
        head = HEAD.replace("Dollars in thousands", "")
        for value, expected in (("4,649", [4_649_000]), ("4,651", []), ("46", [])):
            with self.subTest(value=value):
                observations = locate(filing(head, ROW.replace(">48<", f">{value}<"), text), STORM, META)
                self.assertEqual([o["usd"] for o in observations], expected)
                if observations:
                    proof = observations[0]["evidence"]["unit"]["text"]
                    self.assertIn("Alpha and Echo", proof)

    def test_aggregate_cannot_cross_new_event(self):
        rows = ("<tr><td>Hurricane Echo</td></tr><tr><td>Total - Hurricane Echo</td></tr>"
                "<tr><td>Marine</td><td>22</td></tr><tr><td>Hurricane Alpha</td></tr>"
                "<tr><td>All lines</td><td>48</td><td>99</td></tr>")
        self.assertEqual(locate(filing(HEAD, rows), STORM, META), [])


if __name__ == "__main__":
    unittest.main()
