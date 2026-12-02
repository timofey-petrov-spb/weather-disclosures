"""Compare explicitly sourced issuer-level storm loss amounts on the same basis."""

import argparse
from datetime import datetime
from decimal import Decimal
import json
from pathlib import Path
import re


NAME = r"[A-Z][A-Za-z]*(?:-[A-Za-z]+)?"
EVENT = re.compile(rf"\b(?:[Hh]urricanes?|[Tt]ropical [Ss]torms?|[Ss]uper[ ]?[Ss]torms?)\s+({NAME})\b")
NUMBER = r"(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?(?!\d|[.,]\d)"
SCALES = {"thousand": 1_000, "million": 1_000_000, "billion": 1_000_000_000,
          "k": 1_000, "m": 1_000_000, "mn": 1_000_000, "bn": 1_000_000_000}
SCALE = r"(?:thousand|million|billion|mn|bn|m|k)\b"
MONEY = re.compile(rf"(?<![\w$−-])(?:US[ \t]*\$|\$|USD\s+)\s*(?P<number>{NUMBER})(?:\s*(?P<scale>{SCALE}))?(?!\w)", re.I)
FOREIGN = re.compile(r"\b(?:CAD|AUD|GBP|EUR|Cdn|Canadian dollars|euros)\b|(?:CA|AU|NZ|HK|C|A)\$|[€£]", re.I)
NOTE_UNIT = re.compile(r"\b(?:(?:amounts?|figures?|U\.S\. dollars?|dollars?|USD)\s+)?in\s+(thousands|millions|billions|dollars)\b", re.I)
DIRECT_UNIT = re.compile(r"\b(?:stated|expressed|reported|amounts?)\s+(?:are\s+)?(?:in\s+)?(?:whole\s+)?U\.S\. dollars\b", re.I)
BREAK = re.compile(r"(?<=[.!?;])\s+(?=[A-Z“])|\n\s*\n")
EVENT_PHRASE = rf"(?:Hurricane|Tropical Storm|Super ?Storm)\s+{NAME}"
GROSS = re.compile(rf"\bgross\s+(?:(?:ultimate|total|estimated|consolidated|catastrophe|insurance|{EVENT_PHRASE})\s+){{0,4}}loss(?:es)?\b", re.I)
NET = re.compile(rf"\bnet\s+(?:(?:ultimate|total|estimated|consolidated|retained|insurance|{EVENT_PHRASE})\s+){{0,4}}loss(?:es)?\b", re.I)
RETAINED = re.compile(rf"\b(?:retained\s+(?:(?:insurance|{EVENT_PHRASE})\s+)?loss(?:es)?|loss(?:es)?(?: and LAE)?\s+retained\b)", re.I)
NET_CONTEXT = re.compile(r"\b(?:reinsurance recover(?:y|ies)|net of reinsurance|after reinsurance|retained)\b", re.I)
LAE = re.compile(r"\b(?:LAE|loss adjustment expenses?)\b", re.I)
LAE_EXCLUDED = re.compile(r"\b(?:exclud(?:es|ing|ed)|without|before)\s+(?:estimated\s+)?(?:LAE|loss adjustment expenses?)\b", re.I)
LAE_INCLUDED = re.compile(r"\b(?:includ(?:es|ing|ed)|loss(?:es)?\s+(?:and|plus))\s+(?:estimated\s+)?(?:LAE|loss adjustment expenses?)\b", re.I)
ESTIMATE = re.compile(r"\b(?:estimat\w*|ultimate|projected|projecting|anticipated)\b", re.I)
ACTUAL_PERIOD = re.compile(r"\b(?:during|for|in)\s+(?:each\s+|the\s+|this\s+)?(?:first\s+|current\s+|prior\s+|third\s+|fourth\s+|fiscal\s+|\d+\s+)?(?:quarters?|Q[1-4]|year(?:s)? ended|fiscal year|months? ended|three months|six months|nine months)\b", re.I)
OUTSIDE_SCOPE = re.compile(
    r"\b(?:industry[- ]wide|industry gross|industry(?:’s|'s) loss|market losses|"
    r"(?:a|the|our)\s+(?:subsidiary|segment|division|affiliate)|"
    r"(?:for|at|within)\s+(?:(?:the|our)\s+)?[\w-]+\s+(?:segment|division|subsidiary|insurance operations?)|"
    r"policy limits?|reinsurance tower|reinstatement premiums?|written premiums?|ceded premiums?|insurance proceeds|"
    r"(?:claims|losses) paid|paid (?:claims|losses|indemnities)|settlement(?:s| payments?)?|collateral|receivable|"
    r"per (?:share|policy|claim)|not (?:related|attributable))\b", re.I,
)
MONEY_TAIL = re.compile(r"^\s*(?:per\s+(?:share|policy|claim)|of\s+(?:coverage|collateral|premium|reinstatement)|(?:reinsurance\s+)?(?:tower|limit|capacity)|(?:CAD|AUD|GBP|EUR)\b)", re.I)
COLLISION = re.compile(r"\b(?:combined with|together with|industry-wide|gross and net|net and gross|preliminary range|in the range|in excess of|up to|at least|at most|more than|less than|cap(?:ped)? at)\b", re.I)
MORE_STORMS = re.compile(
    rf"\b(?:[Hh]urricanes|[Tt]ropical [Ss]torms)\s+|"
    rf"\b{EVENT_PHRASE}\s+(?:and|or)\s+[A-Z][a-z]+\b|"
    r"\b(?:and|or)\s+(?:other|subsequent|several|another)\s+(?:named\s+)?(?:storms?|hurricanes?|weather events)\b"
)
TAX_NET = re.compile(r"\b(?:after[- ]tax|net of taxes|after income tax(?:es)?)\b", re.I)
COMPONENTS = re.compile(r",\s*including\s+(?=(?:US\s*\$|\$|USD\b))", re.I)
COVERAGE_CODA = re.compile(r",\s*(?:well\s+)?(?:within|below|under)\s+(?:(?:its|our|the company(?:’s|'s))\s+)(?:\$|USD\b)[^.;]{0,40}\breinsurance tower\b", re.I)
COMPONENT_LIST = re.compile(r"\brespectively\b", re.I)
ASSIGN = re.compile(r"\b(?:of|at|as|total\w*|amount\w*|was|were|is|are|estimated|approximat\w*)\b", re.I)
RANGE_TAIL = re.compile(r"^\s*(?:to\b|[–—-])\s*(?:US\s*\$|\$|USD\s+)?\s*\d", re.I)
RANGE_PREFIX = re.compile(r"\bbetween\s*$|\bfrom\s*$", re.I)
AMBIGUOUS_ESTIMATE = re.compile(r"\b(?:approximately|roughly|about|around)\b", re.I)
NET_BRIDGE = re.compile(r"\b(?:net of|after)\s+(?:estimated\s+|anticipated\s+)?reinsurance\s+recover(?:y|ies)\b", re.I)


def normalize(text):
    return " ".join(text.split())


def clauses(text):
    start = 0
    result = []
    for boundary in [*BREAK.finditer(text), None]:
        stop = boundary.start() if boundary else len(text)
        raw = text[start:stop]
        if raw.strip():
            result.append((start + len(raw) - len(raw.lstrip()), raw.strip()))
        if boundary:
            start = boundary.end()
    return result


def evidence(start, quote, within="text", url=None):
    return {"start": start, "end": start + len(quote), "quote": quote, "within": within, "url": url}


def event_names(text):
    return {match[1].casefold() for match in EVENT.finditer(text)}


def heading_scales(text):
    for match in NOTE_UNIT.finditer(text):
        unit = match[1].casefold()
        yield match, 1 if unit == "dollars" else SCALES[unit[:-1]]
    for match in DIRECT_UNIT.finditer(text):
        yield match, 1


def unit_for(report, amount, offset, within="text"):
    url = report.get("url")
    context = report.get("unit_context")
    if isinstance(context, dict):
        context_text = context.get("text", "")
        context_url = context.get("url") or url
    else:
        context_text = context or ""
        context_url = url
    if FOREIGN.search(context_text):
        return None
    if amount["scale"]:
        return {**evidence(offset + amount.start(), amount.group(), within, url),
                "source": "printed_currency_and_scale", "factor": SCALES[amount["scale"].casefold()]}
    supplied = list(heading_scales(context_text))
    prefix = report["text"][:offset + amount.start()] if within == "text" else report["text"]
    embedded = list(heading_scales(prefix))
    if len({factor for _, factor in supplied + embedded}) > 1:
        return None
    if supplied:
        match, factor = supplied[-1]
        return {**evidence(match.start(), match.group(), "unit_context", context_url),
                "source": "source_unit_heading", "factor": factor}
    if embedded:
        match, factor = embedded[-1]
        return {**evidence(match.start(), match.group(), url=url), "source": "source_unit_heading", "factor": factor}
    if context_text.strip():
        return None
    if amount["number"].count(",") >= 2 or amount.group().lstrip().upper().startswith("USD"):
        return {**evidence(offset + amount.start(), amount.group(), within, url), "source": "printed_full_dollars", "factor": 1}
    return None


def value_of(amount, unit):
    value = Decimal(amount["number"].replace(",", "")) * unit["factor"]
    return int(value) if value == value.to_integral_value() else None


def amount_role(text, amount):
    prefix = text[:amount.start()]
    matches = [(m.end(), "gross", m) for m in GROSS.finditer(prefix)]
    matches += [(m.end(), "net", m) for rule in (NET, RETAINED) for m in rule.finditer(prefix)]
    if not matches or len({basis for _, basis, _ in matches}) != 1:
        return None
    _, basis, cue = max(matches, key=lambda match: match[0])
    bridge = prefix[cue.end():]
    if len(bridge) > 160 or MONEY.search(bridge) or MONEY_TAIL.search(text[amount.end():]):
        return None
    if re.search(r"\bpaid\b", bridge, re.I):
        return None
    if not ASSIGN.search(bridge) or RANGE_PREFIX.search(prefix) or RANGE_TAIL.search(text[amount.end():]):
        return None
    if basis == "net" and not NET_CONTEXT.search(text):
        return None
    if basis == "gross" and NET_BRIDGE.search(bridge):
        return None
    if LAE.search(bridge) and lae_status(cue.group() + bridge) == "unstated":
        return None
    return basis


def lae_status(text):
    if LAE_EXCLUDED.search(text):
        return "excluded"
    if LAE_INCLUDED.search(text):
        return "included"
    return "unstated"


def component_lae(report, component, gross):
    """Use a same-note component statement only when its explicit LAE amounts reconcile."""
    offset, text, within = component
    if (not GROSS.search(text) or not LAE_INCLUDED.search(text) or not COMPONENT_LIST.search(text)
            or FOREIGN.search(text) or MORE_STORMS.search(text) or event_names(text)):
        return None
    amounts = list(MONEY.finditer(text))
    if len(amounts) < 2:
        return None
    values = []
    for amount in amounts:
        context = unit_for(report, amount, offset, within)
        if not context:
            return None
        values.append(value_of(amount, context))
    if all(value is not None for value in values) and sum(values) == gross:
        return evidence(offset, text, within, report.get("url"))
    return None


def candidates(report, target):
    source = clauses(report.get("text", ""))
    found = []
    for i, (offset, full) in enumerate(source):
        names = event_names(full)
        event = (offset, full, "text")
        if not names and i:
            event = (*source[i - 1], "text")
            names = event_names(event[1])
        if not names and i == 0 and report.get("event_anchor"):
            event = (0, report["event_anchor"], "event_anchor")
            names = event_names(event[1])
        if names != {target} or MORE_STORMS.search(full) or MORE_STORMS.search(event[1]):
            continue
        coda = COMPONENTS.search(full) or COVERAGE_CODA.search(full)
        statement = full[:coda.start()] if coda else full
        scope_context = report.get("scope_context") or ""
        if (FOREIGN.search(statement) or OUTSIDE_SCOPE.search(statement) or COLLISION.search(statement)
                or ACTUAL_PERIOD.search(statement) or TAX_NET.search(statement)
                or OUTSIDE_SCOPE.search(scope_context) or ACTUAL_PERIOD.search(scope_context)):
            continue
        amounts = list(MONEY.finditer(statement))
        for amount in amounts:
            basis = amount_role(statement, amount)
            if not basis:
                continue
            unit = unit_for(report, amount, offset)
            if not unit:
                continue
            usd = value_of(amount, unit)
            if usd is None:
                continue
            lae = lae_status(statement)
            lae_proof = evidence(offset, statement, url=report.get("url")) if lae != "unstated" else None
            if basis == "gross" and lae == "unstated":
                following = [(*clause, "text") for clause in source[i + 1:i + 3]]
                if report.get("component_context"):
                    following.append((0, report["component_context"], "component_context"))
                for component in following:
                    if lae_proof := component_lae(report, component, usd):
                        lae = "included"
                        break
            digits_after_decimal = len(amount["number"].partition(".")[2])
            rounding = Decimal(unit["factor"]).scaleb(-digits_after_decimal)
            found.append({"usd": usd, "basis": basis, "lae": lae,
                          "estimate": bool(ESTIMATE.search(statement)),
                          "rounding": rounding if AMBIGUOUS_ESTIMATE.search(statement) else Decimal(0),
                          "evidence": {**evidence(offset, full, url=report.get("url")),
                                       "amount": evidence(offset + amount.start(), amount.group(), url=report.get("url")),
                                       "event": evidence(*event, url=report.get("url")), "unit": unit,
                                       "scope": evidence(0, scope_context, "scope_context", report.get("url")) if scope_context else None,
                                       "lae": lae, "lae_evidence": lae_proof}})
    return found


def accepted_at(report):
    value = report.get("accepted_at_utc")
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00")) if value else None
    except ValueError:
        return None


def compare_pair(pair, *, target_basis=None):
    """Compare compatible loss amounts, or retain an explicit review decision."""
    if target_basis not in (None, "gross", "net"):
        raise ValueError("target_basis must be gross, net or None")
    before, after = pair["before"], pair["after"]
    result = {"id": pair["id"], "status": "review", "before_usd": None, "after_usd": None,
              "basis": None, "delta_usd": None, "reason": None,
              "before_evidence": None, "after_evidence": None,
              "before_accession": before.get("accession"), "after_accession": after.get("accession"),
              "before_accepted_at_utc": before.get("accepted_at_utc"), "after_accepted_at_utc": after.get("accepted_at_utc")}
    start, end = accepted_at(before), accepted_at(after)
    if not start or not end or start.utcoffset() is None or end.utcoffset() is None or start >= end:
        return {**result, "reason": "invalid_or_unordered_acceptance"}
    target = pair["event"].split()[-1].casefold()
    left = [item for item in candidates(before, target) if not target_basis or item["basis"] == target_basis]
    right = [item for item in candidates(after, target) if not target_basis or item["basis"] == target_basis]
    if not left or not right:
        return {**result, "reason": "insufficient_explicit_storm_loss_or_unit_evidence"}
    compatible = [(earlier, later) for earlier in left for later in right
                  if (earlier["basis"], earlier["lae"], earlier["estimate"]) == (later["basis"], later["lae"], later["estimate"])]
    if not compatible:
        return {**result, "reason": "different_loss_basis_or_qualifiers"}
    if len(compatible) != 1 or any(len([item for item in side if item["basis"] == compatible[0][0]["basis"]]) != 1
                                  for side in (left, right)):
        return {**result, "reason": "multiple_plausible_loss_amounts_or_bases"}
    earlier, later = compatible[0]
    delta = later["usd"] - earlier["usd"]
    if delta and abs(delta) < max(earlier["rounding"], later["rounding"]) / 2:
        return {**result, "reason": "difference_within_approximate_printed_precision"}
    return {**result, "status": "revised" if delta else "repeated", "before_usd": earlier["usd"],
            "after_usd": later["usd"], "basis": earlier["basis"], "delta_usd": delta,
            "reason": "matching_issuer_event_loss_basis", "before_evidence": earlier["evidence"], "after_evidence": later["evidence"]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--target-basis", choices=("gross", "net"))
    args = parser.parse_args()
    cases = json.loads(args.source.read_bytes())
    rows = [compare_pair(pair, target_basis=args.target_basis) for pair in cases]
    args.output.write_bytes((json.dumps(rows, indent=2, ensure_ascii=False) + "\n").encode("utf-8"))


if __name__ == "__main__":
    main()
