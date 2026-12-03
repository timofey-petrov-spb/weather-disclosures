"""Compare an already located event cell and its literal accounting labels."""
import argparse
import calendar
from datetime import date
from decimal import Decimal
import json
from pathlib import Path
import re
import sys
from urllib.parse import urlsplit


ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent / "scoped"))
import method_v2


NUMBER = r"(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?"
CELL = re.compile(rf"(?:{NUMBER}|\({NUMBER}\))")
SCALE = re.compile(r"\(?(?:(?:US\s+|U\.S\.\s+)?dollars?\s+in|USD\s+in|in)\s+"
                   r"(thousands|millions|billions)(,\s*net of reinsurance)?\)?", re.I)
FACTORS = {"thousands": 1_000, "millions": 1_000_000, "billions": 1_000_000_000}
CLAIMS = re.compile(r"net claims? and claims? expenses? incurred", re.I)
CATASTROPHE = re.compile(r"(?:consolidated property casualty insurance )?catastrophe losses "
                         r"(?:and loss expenses )?incurred", re.I)
EVENT = re.compile(r"(?:hurricane|tropical storm) ([a-z]+)", re.I)
REGION = r"(?:north(?:east|west)?|south(?:east|west)?|east|west|midwest|central|gulf coast)"
PERIOD = re.compile(r"(three months|six months|nine months|year) ended ([a-z]+) (\d{1,2}),?\s*(\d{4})?", re.I)
MONTHS = {name.casefold(): index for index, name in enumerate(calendar.month_name) if name}


def quoted(side, field):
    value = side.get(field)
    if isinstance(value, dict):
        return value.get("text", "")
    return value or ""


def quarter_or_year(side):
    heading = quoted(side, "period_context").strip()
    year_field = quoted(side, "year_context").strip()
    if re.fullmatch(r"\d{4}", year_field) and not heading:
        if re.search(r"\bcalendar years?\b", quoted(side, "period_definition"), re.I):
            year = int(year_field)
            if 1900 <= year <= 2200:
                return date(year, 1, 1), date(year, 12, 31)
        return None
    match = PERIOD.fullmatch(heading)
    if not match or (year_field and (not re.fullmatch(r"\d{4}", year_field)
                                     or match[4] and match[4] != year_field)):
        return None
    month = MONTHS.get(match[2].casefold())
    year = int(match[4] or year_field or 0)
    if not month or not (1900 <= year <= 2200):
        return None
    if int(match[3]) != calendar.monthrange(year, month)[1]:
        return None
    length = {"three months": 3, "six months": 6, "nine months": 9, "year": 12}[match[1].casefold()]
    start_index = 12 * year + month - length
    return date(start_index // 12, start_index % 12 + 1, 1), date(year, month, int(match[3]))


def nested_windows(left, right):
    return right[0] <= left[0] <= left[1] < right[1]


def identify(side, event):
    cell = quoted(side, "text").strip()
    unit = SCALE.fullmatch(quoted(side, "unit_context").strip())
    if not CELL.fullmatch(cell) or not unit:
        return None, "missing_single_cell_or_scale"
    currency = quoted(side, "currency_context").strip().casefold()
    if currency not in {"", "$", "usd", "us dollars", "u.s. dollars"}:
        return None, "unsupported_currency"
    if not currency and not re.search(r"\b(?:dollars?|USD)\b", unit[0], re.I):
        return None, "missing_currency"
    stamp = quarter_or_year(side)
    if not stamp:
        return None, "missing_reporting_period"
    target = EVENT.fullmatch(event)
    if not target:
        return None, "unsupported_event"
    column = quoted(side, "column_context").strip().casefold()
    anchor = quoted(side, "event_anchor").strip().casefold()
    label = quoted(side, "scope_context").strip()
    entity = quoted(side, "entity_scope_context").strip().casefold()
    if (column == anchor == event.casefold() and CLAIMS.fullmatch(label)
            and entity == "consolidated financial statements"):
        if not cell.startswith("("):
            return None, "expense_contribution_sign_unconfirmed"
        measure = "signed_net_incurred_claims_expense"
        basis = "net_of_reinsurance" if unit[2] else "as_reported_net"
    elif column == "total" and CATASTROPHE.fullmatch(label) and unit[2]:
        region = rf"{REGION}(?:\s*,\s*{REGION})*\s*\((?:{re.escape(event)}|{re.escape(target[1])})\)"
        if anchor != event.casefold() and not re.fullmatch(region, anchor, re.I):
            return None, "event_row_is_ambiguous"
        if not label.casefold().startswith("consolidated property casualty insurance ") and entity != "consolidated property casualty insurance results":
            return None, "missing_consolidated_business_scope"
        if entity and entity != "consolidated property casualty insurance results":
            return None, "conflicting_business_scope"
        if cell.startswith("("):
            return None, "loss_reversal_or_negative_development"
        measure, basis = "consolidated_property_casualty_incurred_loss_total", "net_of_reinsurance"
    else:
        return None, "unconfirmed_event_column_or_loss_measure"
    factor = FACTORS[unit[1].casefold()]
    amount = Decimal(cell.strip("()").replace(",", "")) * factor
    if amount != amount.to_integral_value():
        return None, "nonintegral_usd_value"
    return {"usd": int(amount), "measure": measure, "net_definition": basis, "period": stamp,
            "scale": factor}, None


def evidence(side, candidate):
    fields = ("text", "unit_context", "scope_context", "column_context", "event_anchor", "period_context",
              "year_context", "period_definition", "entity_scope_context", "currency_context")
    spans = {}
    for field in fields:
        value = quoted(side, field)
        if value:
            spans[field] = method_v2.frozen.evidence(0, value, field, side["url"])
    return {**spans.pop("text"), **spans, "measure": candidate["measure"],
            "scale": candidate["scale"], "net_definition": candidate["net_definition"],
            "reported_window": [day.isoformat() for day in candidate["period"]]}


def issuer_cik(side):
    url = urlsplit(side.get("url", ""))
    match = re.fullmatch(r"/Archives/edgar/data/(\d+)/\d+/[^/]+", url.path)
    if url.scheme == "https" and url.hostname == "www.sec.gov" and match:
        return int(match[1])
    return None


def compare_pair(pair):
    sides = (pair["before"], pair["after"])
    if not any(s.get("column_context") or CELL.fullmatch(quoted(s, "text").strip()) for s in sides):
        return method_v2.compare_pair(pair)
    before, after = sides
    out = {"id": pair["id"], "status": "review", "basis": None, "delta_usd": None,
           **{f"{name}_{attr}": side.get(attr) for name, side in zip(("before", "after"), sides)
              for attr in ("accession", "accepted_at_utc")},
           "before_usd": None, "after_usd": None, "before_evidence": None, "after_evidence": None}
    early, late = (method_v2.frozen.accepted_at(side) for side in sides)
    if (not early or not late or early.utcoffset() is None or late.utcoffset() is None or early >= late
            or not before.get("accession") or not after.get("accession") or before["accession"] == after["accession"]
            or issuer_cik(before) is None or issuer_cik(before) != issuer_cik(after)):
        return {**out, "reason": "unconfirmed_issuer_or_filing_order"}
    left, error = identify(before, pair["event"])
    if error:
        return {**out, "reason": "before_" + error}
    right, error = identify(after, pair["event"])
    if error:
        return {**out, "reason": "after_" + error}
    if left["measure"] != right["measure"] or left["net_definition"] != right["net_definition"]:
        return {**out, "reason": "different_accounting_measures"}
    if (left["period"][1] > early.date() or right["period"][1] > late.date()
            or not nested_windows(left["period"], right["period"])):
        return {**out, "reason": "reporting_windows_do_not_nest"}
    change = right["usd"] - left["usd"]
    return {**out, "status": "revised" if change else "repeated", "basis": "net", "delta_usd": change,
            "before_usd": left["usd"], "after_usd": right["usd"],
            "before_evidence": evidence(before, left), "after_evidence": evidence(after, right),
            "reason": "single_storm_reported_loss_in_nested_windows"}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    args = parser.parse_args()
    print(json.dumps([compare_pair(p) for p in json.loads(args.source.read_bytes())], indent=2))
