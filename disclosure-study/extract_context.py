"""Extract evidence from fixed SEC excerpts without a language model.

Run: python extract_context.py source-pack.json context_predictions.json
Score: python pilot.py score reference.json context_predictions.json context_score.json
"""

import argparse
from dataclasses import dataclass
import hashlib
import json
from pathlib import Path
import re

from pilot import FINANCIAL, METRIC_RULES, OPERATION, empty, usd, validate
from verify_evidence import NON_USD_OR_PER_UNIT, OUT_OF_SCOPE, STORM_LIST, STORM_NAME


NUMBER = r"(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?(?!\d|[.,]\d)"
UNIT = r"(?:billions?|millions?|thousands?|bn|mm|mn|m|k)\b"
UNITS = {"bn": "billion", "mm": "million", "mn": "million", "m": "million", "k": "thousand"}
DOLLARS = re.compile(
    rf"(?<![\w$−-])(?:US[ \t]*)?\$[ \t]*(?P<low>{NUMBER})(?:[ \t]*(?P<lo_unit>{UNIT}))?"
    rf"(?:[ \t]*(?:to\b|[–—-])[ \t]*\$?[ \t]*(?P<high>{NUMBER})"
    rf"(?:[ \t]*(?P<hi_unit>{UNIT}))?)?(?!\w)",
    re.IGNORECASE,
)
RANGE_TAIL = re.compile(r"\s*(?:to\b|[–—-])\s*\$?\s*-?\d", re.IGNORECASE)
FOREIGN = re.compile(r"\b(?:CAD|AUD|NZD|SGD|HKD|MXN|CRC)\b|[£€¥]|(?:CA|AU|NZ|HK|S)\$", re.IGNORECASE)
TABLE_SCALE = re.compile(r"^\(?(?:(dollar amounts|usd amounts|usd|dollars)\s+)?in\s+(thousands|millions|billions)\)?$", re.IGNORECASE)
TABLE_NUM = re.compile(rf"(?P<currency>\$\s*)?(?P<number>{NUMBER})")
LEGAL = re.compile(r"\b(?:seek(?:s|ing)?\s+damages|lawsuits?|class actions?|unadjudicated|damages in excess of)\b", re.IGNORECASE)
HYPOTHETICAL = re.compile(r"\b(?:may|might|could|would)\s+(?:cause|lead|result|disrupt|increase|reduce|affect|damage)\b", re.IGNORECASE)
DENIAL = re.compile(r"\b(?:no (?:material |significant )?(?:damage|disruption|loss|impact)|not (?:caused|related|associated|attributable))\b", re.IGNORECASE)
INCIDENTAL = re.compile(r"\b(?:following|after|during|prior to|before)\s+(?:the\s+)?(?:hurricane|tropical storm)\b", re.IGNORECASE)
RESTORATION = re.compile(r"\b(?:restor(?:e|ing|ation)|rebuild\w*|reconstruct\w*|repair\w*)\b", re.IGNORECASE)
REVENUE = re.compile(r"\b(?:revenue|net sales|sales)\b", re.IGNORECASE)
FINANCIAL_LOSS = re.compile(r"\b(?:write[- ]off|casualty loss|impairment|recorded (?:a |an )?(?:charge|loss))\b", re.IGNORECASE)
OP_NOTICE = re.compile(
    r"\b(?:without (?:electric )?power|customers?\s+(?:was|were)\s+(?:impacted|affected)|"
    r"(?:damage[ds]?|flood(?:ed|ing)|disrupt(?:ion|ed))\s+(?:to|due to)\b|(?:was|were)\s+damaged\b|"
    r"(?:suspend\w*|disrupt\w*|interrupt\w*)\s+(?:operations?|production)|"
    r"rebuild\w*\b.{0,100}\b(?:devastat\w*|damage[ds]?)\b)", re.IGNORECASE,
)
EVENT_LABEL = rf"(?:[Hh]urricane|[Tt]ropical [Ss]torm|[Ss]uperstorm)\s+({STORM_NAME})"
HEADING = re.compile(rf"^(?:(?i:(?:(?:update|release)\s+)?(?:on )?(?:the )?(?:impacts?|effects?) of ))?{EVENT_LABEL}$")
OTHER_EVENT = re.compile(
    rf"(?:(?:[Tt]he\s+)?(?:[A-Z][a-z]+\s+)?(?:\d{{4}}\s+)?[Ss]torm(?: [Ee]vents?)?|{EVENT_LABEL})"
)
CAUSAL_START = re.compile(r"^(?:as a result of|due to|because of|attributable to|related to|associated with)\b", re.IGNORECASE)
BACK_REFERENCE = re.compile(r"\b(?:the storm|the hurricane|the flooded property|the damaged property)\b", re.IGNORECASE)
EVENT_EFFECT = re.compile(r"\b(?:caused|left|damaged|affected|impacted)\b", re.IGNORECASE)
DIRECT_CAUSE = re.compile(
    rf"\b(?:due to|because of|result(?:s|ing|ed)? from|as a result of|attributable to|related to|associated with|"
    rf"(?:of|from|for)\s+{EVENT_LABEL}|{EVENT_LABEL}\s+(?:caused|led to|drove|resulted in))\b", re.IGNORECASE,
)
GAPS = {"[…]", "[...]", "…"}


@dataclass(frozen=True)
class Span:
    start: int
    text: str

    def as_record(self):
        return {"start": self.start, "end": self.start + len(self.text), "text": self.text}


def lines_of_excerpt(excerpt):
    position = 0
    for raw in excerpt.splitlines(keepends=True):
        line = raw.strip()
        if line and line not in GAPS:
            yield Span(position + len(raw) - len(raw.lstrip()), line)
        position += len(raw)


def storm_names(text):
    return {
        name.casefold()
        for mention in STORM_LIST.findall(text)
        for name in re.findall(STORM_NAME, mention)
        if name != "Hurricane"
    }


def scale_value(number, unit):
    scale = unit.casefold() if unit else None
    if scale and scale.endswith("s"):
        scale = scale[:-1]
    return usd(number, UNITS.get(scale, scale))


def money_terms(text):
    for match in DOLLARS.finditer(text):
        remainder = text[match.end():]
        if RANGE_TAIL.match(remainder) or NON_USD_OR_PER_UNIT.match(remainder):
            continue
        low, low_unit, high, high_unit = match.group("low", "lo_unit", "high", "hi_unit")
        result_low = scale_value(low, low_unit or high_unit)
        result_high = scale_value(high, high_unit or low_unit) if high else result_low
        if result_low is not None and result_high is not None and result_low <= result_high:
            yield match, (result_low, result_high)


def metric_for(primary, context=""):
    if FINANCIAL_LOSS.search(primary):
        return "financial_loss"
    if REVENUE.search(primary):
        return "revenue_impact"
    if re.search(r"\b(?:pre[- ]?tax|after[- ]?tax) impact\b", primary, re.IGNORECASE):
        return "financial_impact"
    if RESTORATION.search(primary):
        return "restoration_cost"
    if REVENUE.search(context):
        return "revenue_impact"
    if RESTORATION.search(context):
        return "restoration_cost"
    return next((name for name, cue in METRIC_RULES if cue.search(primary)), "financial_impact")


def outcome(action, reason, spans=(), *, kind=None, metric=None, money=(None, None), evidence=None):
    record = empty(action)
    if action == "extract":
        record.update(kind=kind, metric=metric, lower_usd=money[0], upper_usd=money[1], evidence=evidence.text)
    return record, reason, [span.as_record() for span in sorted(set(spans), key=lambda span: span.start)]


def ordered_financial(lines, target):
    """Use explicit correspondence only if both ordered lists are recoverable."""
    for index, amounts in enumerate(lines):
        if not re.search(r"\brespectively\b", amounts.text, re.IGNORECASE):
            continue
        pairs = list(money_terms(amounts.text))
        if len(pairs) < 2 or FOREIGN.search(amounts.text):
            continue
        monetary_list = amounts.text[pairs[0][0].start():pairs[-1][0].end()]
        for expression, _ in reversed(pairs):
            start = expression.start() - pairs[0][0].start()
            end = expression.end() - pairs[0][0].start()
            monetary_list = monetary_list[:start] + monetary_list[end:]
        if re.sub(r"\s+|,|\band\b", "", monetary_list, flags=re.IGNORECASE):
            continue
        prefix = amounts.text[:pairs[0][0].start()]
        candidates = [*lines[max(0, index - 2):index], Span(amounts.start, prefix)]
        for event_list in candidates:
            names = storm_names(event_list.text)
            if target not in names:
                continue
            terms = re.split(r"\s*,\s*(?:and\s+)?|\s+and\s+", event_list.text.strip(" \t:;,."), flags=re.IGNORECASE)
            if len(terms) != len(pairs) or not all(OTHER_EVENT.fullmatch(term) for term in terms):
                continue
            target_positions = [i for i, term in enumerate(terms) if target in storm_names(term)]
            if len(target_positions) != 1:
                continue
            context = " ".join(span.text for span in candidates if span is not event_list)
            if not (FINANCIAL.search(context) or RESTORATION.search(context)):
                continue
            match, values = pairs[target_positions[0]]
            money = Span(amounts.start + match.start(), match.group())
            supports = [line for line in candidates if line.text.strip()]
            return outcome("extract", "ordered_storm_amounts", [*supports, amounts, money],
                           kind="financial", metric=metric_for(context), money=values, evidence=money)
    return None


def table_financial(lines, target):
    header = currency = None
    found = []
    for line in lines:
        unit = TABLE_SCALE.fullmatch(line.text)
        if unit:
            header = line
            scale = unit[2]
            currency = line if unit[1] else None
            continue
        if "|" not in line.text:
            header = currency = None
            continue
        if not header:
            continue
        cells = [cell.strip() for cell in line.text.split("|")]
        numeric = TABLE_NUM.fullmatch(cells[1]) if len(cells) == 2 else None
        if numeric and numeric["currency"] and not currency:
            currency = line
        label = cells[0]
        if storm_names(label) != {target} or not FINANCIAL.search(label):
            continue
        if not numeric or not currency:
            return outcome("review", "unresolved_table_columns_or_currency", [header, line])
        value = scale_value(numeric["number"], scale)
        if value is not None:
            found.append(outcome("extract", "table_column_currency_and_scale", [header, currency, line],
                                 kind="financial", metric=metric_for(label), money=(value, value), evidence=line))
    if len(found) > 1:
        return outcome("review", "multiple_target_table_rows")
    if found:
        return found[0]
    return None


def event_context(lines, index, target):
    line = lines[index]
    if storm_names(line.text) == {target}:
        return [line]
    for position in range(index - 1, max(-1, index - 3), -1):
        previous = lines[position]
        if storm_names(previous.text) != {target}:
            continue
        if HEADING.fullmatch(previous.text) or (EVENT_EFFECT.search(previous.text) and BACK_REFERENCE.search(line.text)):
            return lines[position:index + 1]
        break
    after = lines[index + 1:index + 2]
    if after and CAUSAL_START.match(after[0].text) and storm_names(after[0].text) == {target}:
        return [line, after[0]]
    return []


def contextual_options(lines, target):
    for index, line in enumerate(lines):
        text = line.text
        if "|" in text or FOREIGN.search(text) or HYPOTHETICAL.search(text) or DENIAL.search(text):
            continue
        anchor = event_context(lines, index, target)
        if not anchor:
            continue
        matches = list(money_terms(text))
        previous = lines[index - 1:index] if index else []
        previous_cue = [span for span in previous if FINANCIAL.search(span.text) and not list(money_terms(span.text))]
        context = " ".join(span.text for span in [*previous_cue, *anchor] if span != line)
        if matches and INCIDENTAL.search(text) and not CAUSAL_START.match(text):
            continue
        linked = len(anchor) > 1 or DIRECT_CAUSE.search(text)
        if linked and len(matches) == 1 and (FINANCIAL.search(text) or FINANCIAL.search(context)):
            match, values = matches[0]
            money = Span(line.start + match.start(), match.group())
            yield outcome("extract", "contextual_usd", [*previous_cue, *anchor, money],
                          kind="financial", metric=metric_for(text, context), money=values, evidence=line)
        if "$" not in text and (OPERATION.search(text) or OP_NOTICE.search(text)):
            yield outcome("extract", "operational_impact", anchor, kind="operational",
                          metric="operational_disruption", evidence=line)


def extract(case):
    lines = list(lines_of_excerpt(case["text"]))
    target = case["event"].split()[-1].casefold()
    names = {name for line in lines for name in storm_names(line.text)}
    if target not in names:
        return outcome("ignore", "no_target_event")
    if OUT_OF_SCOPE.search(case["text"]):
        return outcome("ignore", "explicitly_excluded_impact")
    if LEGAL.search(case["text"]):
        return outcome("review", "unresolved_legal_claim")
    ordered = ordered_financial(lines, target)
    if ordered:
        return ordered
    if names != {target}:
        return outcome("review", "multiple_storms_without_separate_amount")
    table = table_financial(lines, target)
    if table:
        return table
    options = list(contextual_options(lines, target))
    financial = [option for option in options if option[0]["kind"] == "financial"]
    if len(financial) == 1:
        return financial[0]
    if len(options) == 1:
        return options[0]
    if options or "$" in case["text"] or "|" in case["text"]:
        return outcome("review", "unresolved_or_competing_impact")
    return outcome("ignore", "no_documented_impact")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    source = args.source.read_bytes()
    cases = json.loads(source)
    if isinstance(cases, dict):
        cases = cases["items"]
    predictions = []
    for case in cases:
        record, reason, spans = extract(case)
        predictions.append({"id": case["id"], "record": record, "reason": reason,
                            "source_spans": spans, "valid_evidence_and_schema": validate(record, case["text"])})
    result = {"method": "contextual_rules", "input_sha256": hashlib.sha256(source).hexdigest(),
              "predictions": predictions}
    args.output.write_bytes((json.dumps(result, indent=2, ensure_ascii=False) + "\n").encode())


if __name__ == "__main__":
    main()
