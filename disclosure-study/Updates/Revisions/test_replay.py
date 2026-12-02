import unittest

from full_replay import candidates


class NotesScopeTests(unittest.TestCase):
    row = {"url":"https://example.test/filing", "accepted_at_utc":"2022-10-01T10:00:00Z", "accession":"example"}
    heading = "Notes to Consolidated Financial Statements (unaudited)"
    statement = "Gross losses related to Hurricane Ian were estimated at $15,000."

    def test_scale_does_not_cross_mda_boundary(self):
        blocks = [self.heading, "(Amounts in thousands)", self.statement,
                  "ITEM 2 – MANAGEMENT’S DISCUSSION", self.statement]
        rows = candidates(self.row, blocks)
        self.assertEqual([(i, scale) for i, scale, _ in rows], [(2, 1), (4, None)])

    def test_table_caption_does_not_supply_note_wide_units(self):
        rows = candidates(self.row, [self.heading, "Note 3", "(Amounts in millions)", self.statement])
        self.assertIsNone(rows[0][2])

    def test_units_printed_with_amount_can_stand_alone(self):
        rows = candidates(self.row, [self.heading, self.statement.replace("$15,000", "$15 million")])
        self.assertEqual(rows[0][2]["unit_context"], "")
