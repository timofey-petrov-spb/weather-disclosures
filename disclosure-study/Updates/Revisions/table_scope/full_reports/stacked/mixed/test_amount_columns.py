import unittest

from amount_columns import locate


META = {"report_date": "2023-09-30", "form": "10-Q"}
INTRO = "The following tables show consolidated total losses and LAE for each division (in millions)."
TOP = """<div>{intro}</div><div>{period}</div><table>
<tr><th></th><th colspan="2">West</th><th colspan="2">East</th><th colspan="2">Total</th></tr>
<tr><th></th>{heads}</tr>
<tr><td>{metric}</td>{aggregate}</tr>
<tr><td colspan="7">2023 Events:</td></tr>
<tr><td>{event}</td>{event_row}</tr></table>"""
RESERVES = """<div>NOTES TO CONSOLIDATED FINANCIAL STATEMENTS</div>
<div>The following table sets forth the activity in the liability for unpaid losses and loss adjustment expenses (in thousands).</div>
<table><tr><th></th><th>Nine Months Ended</th></tr>
<tr><th></th><th>September 30,</th></tr><tr><th></th><th>2023</th></tr>
<tr><td>Gross unpaid losses and loss adjustment expenses, beginning of period</td><td>$</td></tr>
<tr><td>Net unpaid losses and loss adjustment expenses, beginning of period</td><td>21000</td></tr>
<tr><td>Add: Losses and loss adjustment expenses incurred related to:</td></tr>
<tr><td>Total losses and loss adjustment expenses incurred</td><td>100000</td></tr>
<tr><td>Net unpaid losses and loss adjustment expenses, end of period</td><td>120000</td></tr></table>"""


def document(flip=False, intro=INTRO, period="Nine Months Ended September 30, 2023",
             metric="Total net losses and LAE", event="Hurricane Nova", total="25", extra=""):
    def cells(values):
        return "".join("<td>" + str(value) + "</td>" for value in values)
    def pair(amount, rate):
        return (rate, amount) if flip else (amount, rate)
    heads = cells(pair("$", "%") * 3)
    # A percent suffix can be printed in the individual percentage cells or exist only in the headers.
    aggregate = cells(pair("40", "80.0%") + pair("60", "50.0%") + pair("100", "59.0%"))
    event_row = cells(pair("10", "20.0") + pair("15", "12.5") + pair(total, "14.7"))
    body = TOP.format(intro=intro, period=period, heads=heads, metric=metric, aggregate=aggregate,
                      event=event, event_row=event_row)
    return ("<html><body>" + extra + body + "</body></html>").encode()


class GroupedAmountTest(unittest.TestCase):
    def test_select_dollar_under_total_in_either_column_order(self):
        for flip in (False, True):
            with self.subTest(flip=flip):
                result, = locate(document(flip=flip), "Hurricane Nova", META)
                self.assertEqual((result["usd"], result["basis"], result["entity_scope"]),
                                 (25_000_000, "net", "consolidated"))
                self.assertEqual(result["period_start"], "2023-01-01")
                self.assertEqual(result["evidence"]["column"]["text"], "$")
                self.assertEqual(result["evidence"]["percentage_header"]["text"], "%")
                self.assertEqual(result["evidence"]["business_group"]["text"], "Total")

    def test_inferred_net_only_after_dated_cross_statement_agreement(self):
        for reserves, expected in ((RESERVES, 1),
                                  (RESERVES.replace("100000", "98500"), 0),
                                  (RESERVES.replace("Nine Months Ended", "Three Months Ended"), 0),
                                  (RESERVES.replace("Net unpaid", "Gross unpaid"), 0),
                                  (RESERVES.replace("CONSOLIDATED", "SUBSIDIARY"), 0),
                                  (RESERVES.replace("in thousands", "in millions"), 0),
                                  ("", 0)):
            with self.subTest(change=reserves[:70]):
                results = locate(document(metric="Total losses and LAE", extra=reserves), "Hurricane Nova", META)
                self.assertEqual(len(results), expected)
                if results:
                    self.assertEqual(results[0]["evidence"]["basis_amount"]["text"], "100000")
                    self.assertEqual(results[0]["evidence"]["amount"]["text"], "25")

    def test_withhold_misaligned_unscaled_negative_or_pooled(self):
        cases = [
            document(total="14.7"), document(total="(25)"), document(total="-25"), document(total="25%"),
            document(event="Hurricanes Nova and Echo"), document(intro=INTRO.replace("millions", "millions of CAD")),
            document(intro=INTRO.replace("(in millions)", "")), document(intro=INTRO.replace("consolidated", "")),
            document(period="Nine Months Ended September 30, 2022"), document().replace(b"2023 Events:", b"Prior period events:"),
            document().replace(b"<td>%</td>", b"<td>$</td>"),
            document().replace(b"<td>$</td>", b"<td>EUR</td>"),
        ]
        for i, data in enumerate(cases):
            with self.subTest(change=i):
                self.assertEqual(locate(data, "Hurricane Nova", META), [])
