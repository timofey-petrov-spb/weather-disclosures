from pathlib import Path
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parent))
from run import decide
from review_score import endpoint


class PolicyTests(unittest.TestCase):
    def test_prefer_unique_net_without_conflating_measure(self):
        def filing(year):
            acc = f"0000000001-{str(year)[-2:]}-000001"
            return {"report_date":f"{year}-12-31","accepted_at_utc":f"{year+1}-02-01T10:00:00Z",
                    "url":f"https://www.sec.gov/Archives/edgar/data/1/{acc.replace('-','')}/form.htm","accession":acc}
        pair = {"id":"P","event":"Hurricane Iris","before":filing(2017),"after":filing(2018)}
        def rows(year):
            return [{"event":pair["event"],"measure":"loss","entity_scope":"group","footprint":"2017 Iris",
                     "period_start":"2017-01-01","period_end":f"{year}-12-31","basis":basis,"usd":usd}
                    for basis,usd in (("net",10),("gross",15))]
        x = {"before":{"all":rows(2017)},"after":{"all":rows(2018)}}
        self.assertEqual(decide(pair,x,("all",))["status"],"review")
        self.assertEqual(decide(pair,x,("all",),True)["basis"],"net")
        for side in x:
            x[side]["all"].append({**x[side]["all"][0],"measure":"net effect on earnings","usd":6})
        self.assertEqual(decide(pair,x,("all",),True)["status"],"review")

    def test_wrong_substring_or_card_does_not_pass_literal_gate(self):
        packet = {"cards":[{"card":1,"body":"The loss was $35.7 million.","context":[]}]}
        side = {"card":1,"amount":"35.7","quote":"$35.7 million","scale":1000000,"basis":"net"}
        self.assertEqual(endpoint(side,packet),35700000)
        for override in ({"amount":"5.7"},{"quote":"$35.8 million"},{"card":2}):
            with self.assertRaises(ValueError):
                endpoint({**side,**override},packet)
