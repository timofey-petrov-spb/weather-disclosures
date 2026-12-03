import unittest
from retrieve import select


class PassageTests(unittest.TestCase):
    def test_loss_before_passing_mention_and_skip_hidden(self):
        raw = b"<html><body><p>Ike was a major storm.</p><p style='display: none'>Ike net loss $91.</p><p>Our net loss from Ike was $23 million.</p></body></html>"
        cards = select(raw, "Hurricane Ike")
        self.assertIn("major", cards["document_order"][0]["text"])
        self.assertIn("$23", cards["ranked"][0]["text"])
        self.assertEqual(len(cards["ranked"]), 2)

    def test_cap_and_complete_row(self):
        raw = b"<table><tr><th>Catastrophe losses</th><th>Total</th></tr><tr><td>Hurricane Ike</td><td>123.2</td></tr></table>"
        card, = select(raw, "Ike")["ranked"]
        self.assertEqual(card["kind"], "row")
        self.assertIn("123.2", card["text"])
        self.assertTrue(card["xpath"].endswith("tr[2]"))

    def test_number_outside_excerpt_not_visible(self):
        raw = ("<p>The loss for Ike " + "was pending. " * 80 + "$98 million.</p>").encode()
        card, = select(raw, "Ike")["ranked"]
        self.assertLessEqual(len(card["text"]), 540)
        self.assertNotIn("$98", card["text"])

