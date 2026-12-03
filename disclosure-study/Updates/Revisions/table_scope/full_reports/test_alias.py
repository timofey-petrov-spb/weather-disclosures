import unittest

from lxml import html

from alias import bindings, normalized, row_code


TABLE = "<table><tr><td>Cat 7183 (Sep. 7–8)</td><td>400</td></tr></table>"


def example(body):
    root = html.fromstring("<html><body>" + body + "</body></html>")
    return root.xpath("//table")[0]


class TableCodeTests(unittest.TestCase):
    def test_explicit_aliases_in_a_pooled_sentence(self):
        table = example("<div>" + TABLE + "</div><div><span>Hurricane Hugo (Cat 7183) and "
                        "Hurricane Luis (Cat 4192) had combined claims.</span></div>")
        proof = bindings(table, "Hurricane Hugo")["7183"]
        node, = table.getroottree().xpath(proof["xpath"])
        self.assertEqual(normalized(node)[proof["start"]:proof["end"]], "Hurricane Hugo (Cat 7183)")
        self.assertEqual(proof["relation"], "after_table")
        self.assertEqual(bindings(table, "Luis"), {})

    def test_reverse_mapping_in_caption_and_intro(self):
        intro = "<p>The following table includes PCS Cat No. 7183 (Hurricane Hugo).</p>" + TABLE
        self.assertIn("7183", bindings(example(intro), "Hugo"))
        with_caption = TABLE.replace("<tr>", "<caption>Cat 7183 (Hurricane Hugo)</caption><tr>")
        self.assertEqual(bindings(example(with_caption), "Hugo")["7183"]["relation"], "table_caption")

    def test_disputed_codes_require_review(self):
        for note in ("Hurricane Hugo (Cat 7183) and Hurricane Luis (Cat 7183).",
                     "Hurricane Hugo (Cat 7183) and Hurricane Hugo (Cat 4192).",
                     "Hurricane Luis and Hurricane Hugo (Cat 7183).",
                     "Cat 4192 and Cat 7183 (Hurricane Hugo).",
                     "Hurricane Hugo (Cat 7183). Cat 7183 (Hurricane Hugo and Luis).",
                     "Hurricane Hugo (Cat 7183). Hurricane Hugo (Cat 7183 and 4192).",
                     "These claims were incorrectly attributed to Hurricane Hugo (Cat 7183)."):
            with self.subTest(note=note):
                self.assertEqual(bindings(example(TABLE + "<p>" + note + "</p>"), "Hugo"), {})

    def test_no_alias_across_section_or_table(self):
        note = "<p>Hurricane Hugo (Cat 7183)</p>"
        for body in (TABLE + "<h3>Another segment</h3>" + note,
                     "<section>" + TABLE + "</section><section>" + note + "</section>",
                     TABLE + TABLE + note, TABLE + note + TABLE, note + TABLE,
                     TABLE + "<div><h3>Different topic</h3>" + note + "</div>",
                     TABLE + "<p>See the following table for Hurricane Hugo (Cat 7183).</p>" + TABLE):
            with self.subTest(body=body):
                self.assertEqual(bindings(example(body), "Hugo"), {})

    def test_do_not_guess_from_matching_numbers_or_storm_names(self):
        for note in ("Hurricane Hugo led to 7,183 claims.",
                     "The last storm was Hugo. Cat 7183 reported losses.",
                     "Cat 7183 involved Hurricane Hugo and other storms."):
            table = example(TABLE + "<p>" + note + "</p>")
            self.assertEqual(bindings(table, "Hugo"), {})
        self.assertEqual(row_code("PCS Cat #7183"), "7183")
        self.assertEqual(row_code("Cat 7183 (Sept. 7-8)"), "7183")
        for label in ("7,183", "Cat 7183 + Cat 4192", "Cat 7183 (and other storms)", "Cat 7183 incurred losses"):
            self.assertIsNone(row_code(label))


if __name__ == "__main__":
    unittest.main()
