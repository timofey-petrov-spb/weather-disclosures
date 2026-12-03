import unittest

from lxml import html

from locator import locate, visible


def direct_table():
    return """<html><body>
    <p>The following table shows the impact on our consolidated financial statements.</p>
    <table><tr><td>($ in millions)</td><td colspan="3">Nine months ended September 30, 2017</td></tr>
    <tr><td>Storm</td><td>Gross reported losses &amp; LAE</td><td>Claim Count</td><td>Premiums</td></tr>
    <tr><td>Hurricane Mira</td><td>10.23</td><td>847</td><td>15</td></tr></table></body></html>"""


def coded_table():
    return """<html><body>
    <p>The following table provides P&amp;C segment gross reported losses and LAE by catastrophe event.</p>
    <table><tr><td colspan="3">For the nine months ended September 30, 2019</td>
    <td colspan="3">For the nine months ended September 30, 2018</td></tr>
    <tr><td>($ in thousands) Catastrophe event</td><td>Reported Losses &amp; LAE</td><td>Claim Count</td>
    <td>Catastrophe event</td><td>Reported Losses &amp; LAE</td><td>Claim Count</td></tr>
    <tr><td>Cat 7111 (Sep 8-9)</td><td>2,150</td><td>422</td>
    <td>Cat 7001 (Sept 2-3)</td><td>5,000</td><td>80</td></tr></table>
    <p>Hurricane Mira (Cat 7111) affected the coast.</p></body></html>"""


def geographic_table():
    return """<html><body><h2>Consolidated Property Casualty Insurance Results</h2>
    <p>The following table shows catastrophe losses incurred for the past two calendar years.</p>
    <h3>Catastrophe Losses Incurred</h3>
    <table><tr><td>(Dollars in millions, net of reinsurance)</td></tr>
    <tr><td>Region</td><td>Other</td><td>Total</td></tr><tr><td>2019</td></tr>
    <tr><td>South (Mira)</td><td>11</td><td>21</td></tr></table></body></html>"""


def search(text):
    return locate(text.encode(), "Hurricane Mira")


class TableLocatorTests(unittest.TestCase):
    def test_loss_column_and_period_follow_the_amount(self):
        source = direct_table()
        result, = search(source)
        self.assertEqual((result["usd"], result["basis"], result["period_start"], result["period_end"]),
                         (10_230_000, "gross", "2017-01-01", "2017-09-30"))
        tree = html.fromstring(source)
        for span in result["evidence"].values():
            node, = tree.xpath(span["xpath"])
            self.assertIn(span["text"], visible(node))

    def test_ambiguous_units_sign_range_and_aggregate(self):
        for old, new in (("($ in millions)", "(CAD in millions)"), ("10.23", "(10.23)"),
                         ("10.23", "10–11"), ("Hurricane Mira", "Hurricane Mira and Iris"),
                         ("Gross reported losses &amp; LAE", "Reinstatement premiums"),
                         ("consolidated financial statements", "investment strategy")):
            with self.subTest(new=new):
                self.assertEqual(search(direct_table().replace(old, new)), [])

    def test_code_binds_only_its_period_and_money_column(self):
        result, = search(coded_table())
        self.assertEqual((result["usd"], result["period_end"]), (2_150_000, "2019-09-30"))
        self.assertIn("Cat 7111", result["evidence"]["event_definition"]["text"])
        self.assertEqual(search(coded_table().replace("Hurricane Mira (Cat 7111)", "a named storm")), [])

    def test_section_year_and_geography(self):
        result, = search(geographic_table())
        self.assertEqual((result["period_start"], result["period_end"], result["usd"], result["footprint"]),
                         ("2019-01-01", "2019-12-31", 21_000_000, "south"))
        for old, new in (("catastrophe losses incurred", "fourth quarter catastrophe losses incurred"),
                         ("Consolidated Property Casualty Insurance Results", "Personal Lines Insurance Results"),
                         ("South (Mira)", "South (Mira, Iris)"),
                         ("(Dollars in millions, net of reinsurance)", "(Dollars in millions)")):
            with self.subTest(new=new):
                self.assertEqual(search(geographic_table().replace(old, new)), [])

    def test_hidden_spacer_and_column_change(self):
        self.assertEqual(search(direct_table().replace("<td>10.23", '<td style="display:none">99</td><td>10.23'))[0]["usd"],
                         10_230_000)
        changed = direct_table().replace("<tr><td>Hurricane", "<tr><td>Event</td><td>Recoveries</td></tr><tr><td>Hurricane")
        self.assertEqual(search(changed), [])


if __name__ == "__main__":
    unittest.main()
