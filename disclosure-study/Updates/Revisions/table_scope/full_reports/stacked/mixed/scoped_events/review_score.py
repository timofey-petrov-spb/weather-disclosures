"""Validate cited source strings and score an independent, packet-only second reading."""
from decimal import Decimal
import re

from run import load

NUM = re.compile(r"(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?")


def endpoint(side, packet):
    card, = [c for c in packet["cards"] if c["card"] == side["card"]]
    amount, quote = side["amount"], side["quote"]
    if (not NUM.fullmatch(amount) or not any(quote in v for v in [card["body"], *card["context"]])
            or not re.search(r"(?<![\d,.])" + re.escape(amount) + r"(?!\d|[.,]\d)", quote)
            or side["scale"] not in (1, 1000, 1000000, 1000000000) or side["basis"] not in ("net", "gross")):
        raise ValueError("Unsupported amount or non-verbatim evidence in a cited card")
    usd = Decimal(amount.replace(",", "")) * side["scale"]
    if usd != usd.to_integral_value():
        raise ValueError("Nonintegral USD value")
    return int(usd)


def score(packets, responses, references):
    refs = {r["id"]: r for r in references}
    answers = {r["id"]: r for r in responses}
    ids = {p["id"] for p in packets}
    if ids != refs.keys() or ids != answers.keys() or len(responses) != len(ids):
        raise ValueError("Incomplete review inventory")
    counts = dict(exact=0,wrong=0,missed=0,correctly_withheld=0)
    cases = []
    for packet in packets:
        key = packet["id"]
        ref, response = refs[key], answers[key]
        claim = None
        if response["status"] == "review":
            if response["before"] is not None or response["after"] is not None:
                raise ValueError("Review contains a numerical claim")
            outcome = "correctly_withheld" if ref["status"] == "review" else "missed"
        else:
            before, after = [endpoint(response[name], packet[name]) for name in ("before", "after")]
            basis = response["before"]["basis"]
            status = "repeated" if before == after else "revised"
            if response["after"]["basis"] != basis or response["status"] != status:
                raise ValueError("Status or basis inconsistent")
            claim = {"basis":basis,"before_usd":before,"after_usd":after,"delta_usd":after-before,"status":status}
            outcome = "exact" if all(claim[k] == ref[k] for k in ("basis","before_usd","after_usd","status")) else "wrong"
        counts[outcome] += 1
        cases.append({"id":key,"issuer":packet["issuer"],"outcome":outcome,"claim":claim})
    return {"pairs":len(packets),"counts":counts,"cases":cases}
