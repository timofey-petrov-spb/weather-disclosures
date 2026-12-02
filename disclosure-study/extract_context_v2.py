"""Extend the frozen excerpt reader with scoped accounting and operations rules.

Run: python extract_context_v2.py source-pack.json context_v2_predictions.json
Score: python pilot.py score reference.json context_v2_predictions.json context_v2_score.json
"""

import argparse
import hashlib
import json
from pathlib import Path
import re

import extract_context as first
from pilot import FINANCIAL, validate


LOSS = re.compile(
    r"\b(?:(?:net|gross|casualty|recorded|recognized)\s+(?:property\s+|storm\s+)?loss(?:es)?|"
    r"(?:recognized|recorded|incurred)\s+(?:an?\s+)?(?:impairment|loss|write[- ]off))\b", re.IGNORECASE,
)
RECOVERY = re.compile(
    r"\b(?:covered business interruption|business interruption insurance|"
    r"insurance (?:proceeds|reimbursements?|recover(?:y|ies)|receivables?)|reimbursed by (?:the |our )?insurance)\b",
    re.IGNORECASE,
)
EXPOSURE = re.compile(
    r"\b(?:qualif(?:y|ies|ying) for|may (?:recover|receive|qualify)|potential (?:coverage|recovery)|"
    r"maximum (?:policy |insurance )?(?:limit|coverage)|policy limits?|insurance limit|deductible of)\b", re.IGNORECASE,
)
POOLED = re.compile(r"\b(?:in part|partly attributable|combined (?:costs?|loss(?:es)?)|unallocated)\b", re.IGNORECASE)
DENOMINATOR = re.compile(
    r"\s*(?:per\s+|for each\s+|/)\s*(?:diluted\s+)?(?:share|unit|claim|customer|"
    r"property|household|day|hour|week|month|year|MWh|kWh|MW|kW|gallon|ton|barrel)s?\b", re.IGNORECASE,
)
DURATION = re.compile(r"\b(?:lost|missed|loss of)\b[^.;]{0,80}\b(?:operating|production|work) days\b", re.IGNORECASE)
DELIVERY = re.compile(
    r"\b(?:deliver(?:y|ies)|closings?|completions?)\b[^.;]{0,150}\b(?:delay\w*|postpon\w*|defer\w*|reschedul\w*)\b|"
    r"\b(?:delay\w*|postpon\w*|defer\w*|reschedul\w*)\b[^.;]{0,85}\b(?:deliver(?:y|ies)|closings?|completions?)\b", re.IGNORECASE,
)
NOTE_SCALE = re.compile(
    r"[\[(]?\s*(?:\b(?:usd|dollars?|dollar amounts)\s+)?in\s+(thousands|millions|billions)"
    r"(?:\s*,?\s*except\s+(?:share|unit|per.share|as otherwise|where otherwise)[^\])\n]*)?\s*[\])]?", re.IGNORECASE,
)
TABLE_COLUMNS = re.compile(r"\b(?:year|period|months?)\s+ended\b|\b(?:19|20)\d{2}\b", re.IGNORECASE)
TABLE_INTRO = re.compile(r"\b(?:presented|shown|summarized|set forth)\s+below\b", re.IGNORECASE)
TOTAL_LABEL = re.compile(r"\b(?:total|net)\s+(?:recorded\s+)?(?:property\s+)?(?:loss|impairment)|loss\s+from\s+damage", re.IGNORECASE)
CLAUSE_BREAK = re.compile(r";\s+|(?<=[.!?])\s+(?=[A-Z])")
SECTION = re.compile(r"^\s*(?:note\s+\d+\b|\d+\.\s+\w+)", re.IGNORECASE)
NAMED_DISRUPTION = re.compile(rf"\b{first.EVENT_LABEL}\s+(?:left|forced|closed|damaged|disrupted|affected|suspended)\b", re.IGNORECASE)


def clauses(lines):
    for line in lines:
        start = 0
        for separator in [*CLAUSE_BREAK.finditer(line.text), None]:
            end = separator.start() if separator else len(line.text)
            if line.text[start:end]:
                yield first.Span(line.start + start, line.text[start:end])
            if separator:
                start = separator.end()


def valid_amounts(text):
    return [
        (match, values) for match, values in first.money_terms(text)
        if not DENOMINATOR.match(text[match.end():])
    ]


def scaled(match):
    return bool(match["lo_unit"] or match["hi_unit"])


def financial_role(text):
    if LOSS.search(text):
        return "financial_loss"
    if RECOVERY.search(text):
        return "insurance_recovery"
    return first.metric_for(text)


def with_money(line, match, values, reason, spans=()):
    money = first.Span(line.start + match.start(), match.group())
    return first.outcome("extract", reason, [*spans, line, money], kind="financial",
                         metric=financial_role(line.text), money=values, evidence=line)


def isolated_options(lines, target, all_names, has_note_scale):
    """Use explicit local attribution even when a neighboring clause names another storm."""
    for clause in clauses(lines):
        text = clause.text
        if first.storm_names(text) != {target}:
            continue
        if ("|" in text or first.FOREIGN.search(text) or first.HYPOTHETICAL.search(text)
                or first.DENIAL.search(text) or EXPOSURE.search(text) or POOLED.search(text)):
            continue
        matches = valid_amounts(text)
        attributed = first.DIRECT_CAUSE.search(text)
        if attributed and len(matches) == 1 and (len(all_names) > 1 or LOSS.search(text) or RECOVERY.search(text)):
            if LOSS.search(text) or RECOVERY.search(text) or FINANCIAL.search(text):
                match, values = matches[0]
                if scaled(match) or not has_note_scale:
                    yield with_money(clause, match, values, "isolated_financial_role")
        operational = DURATION.search(text) or DELIVERY.search(text) or first.OP_NOTICE.search(text) or first.OPERATION.search(text)
        if "$" not in text and operational and (attributed or NAMED_DISRUPTION.search(text)):
            yield first.outcome("extract", "isolated_operational_effect", [clause], kind="operational",
                                metric="operational_disruption", evidence=clause)


def inherited_options(lines, target, all_names):
    """Inherit a dollar magnitude scale only from a named, compatible source heading."""
    if all_names != {target}:
        return
    unit_header = None
    event_anchor = event_index = None
    for index, line in enumerate(lines):
        if SECTION.match(line.text):
            unit_header = event_anchor = event_index = None
        unit = NOTE_SCALE.fullmatch(line.text)
        if unit:
            unit_header = (index, line, unit[1])
            continue
        names = first.storm_names(line.text)
        if names:
            if (first.HEADING.fullmatch(line.text) or first.CAUSAL_START.match(line.text)
                    or first.DIRECT_CAUSE.search(line.text)):
                event_anchor, event_index = line, index
            else:
                event_anchor = event_index = None
        if not event_anchor or "|" in line.text:
            continue
        if (event_anchor != line and not first.HEADING.fullmatch(event_anchor.text)
                and not first.CAUSAL_START.match(event_anchor.text)):
            continue
        if (first.FOREIGN.search(line.text) or EXPOSURE.search(line.text) or POOLED.search(line.text)
                or first.HYPOTHETICAL.search(line.text) or first.DENIAL.search(line.text)):
            continue
        if "$" not in line.text and (DURATION.search(line.text) or DELIVERY.search(line.text)):
            if first.HEADING.fullmatch(event_anchor.text) and index - event_index <= 2:
                yield first.outcome("extract", "operational_effect_under_heading", [event_anchor, line],
                                    kind="operational", metric="operational_disruption", evidence=line)
        if not unit_header or index - unit_header[0] > 5 or index - event_index > 4:
            continue
        if not (LOSS.search(line.text) or RECOVERY.search(line.text)):
            continue
        amounts = valid_amounts(line.text)
        if len(amounts) != 1:
            continue
        match, _ = amounts[0]
        if scaled(match):
            continue
        low = first.scale_value(match["low"], unit_header[2])
        high = first.scale_value(match["high"], unit_header[2]) if match["high"] else low
        if low is not None and high is not None and low <= high:
            yield with_money(line, match, (low, high), "note_units_and_financial_role", [unit_header[1], event_anchor])


def loss_table(lines, target, all_names):
    """Read an explicitly presented event-loss table with a single value column."""
    if all_names != {target}:
        return None
    candidates = []
    for index, line in enumerate(lines):
        cells = [cell.strip() for cell in line.text.split("|")]
        if len(cells) != 2 or not (scale := NOTE_SCALE.fullmatch(cells[0])) or not TABLE_COLUMNS.search(cells[1]):
            continue
        up = lines[max(0, index - 4):index]
        heading = next((span for span in up if first.HEADING.fullmatch(span.text)
                        and first.storm_names(span.text) == {target}), None)
        loss_intro = next((span for span in up if LOSS.search(span.text)), None)
        table_intro = next((span for span in up if TABLE_INTRO.search(span.text)), None)
        if not heading or not loss_intro or not table_intro or heading.start >= loss_intro.start:
            continue
        offset = None
        for row in lines[index + 1:]:
            values = [cell.strip() for cell in row.text.split("|")]
            if len(values) != 2:
                break
            label, value = values
            if RECOVERY.search(label) and re.fullmatch(r"\(\s*\$?\s*[\d,.]+\s*\)", value):
                offset = row
                continue
            if not (TOTAL_LABEL.search(label) or (not label and offset)):
                continue
            money = first.TABLE_NUM.fullmatch(value)
            if not money or not money["currency"]:
                continue
            value = first.scale_value(money["number"], scale[1])
            if value is not None:
                sources = [heading, loss_intro, table_intro, line, row]
                if offset:
                    sources.append(offset)
                candidates.append(first.outcome("extract", "standalone_loss_table_total", sources, kind="financial",
                                               metric="financial_loss", money=(value, value), evidence=row))
    if len(candidates) == 1:
        return candidates[0]
    return None


def extract(case):
    original = first.extract(case)
    original_record, original_reason, original_spans = original
    if original_reason in {"no_target_event", "explicitly_excluded_impact", "unresolved_legal_claim", "ordered_storm_amounts"}:
        return original
    lines = list(first.lines_of_excerpt(case["text"]))
    target = case["event"].split()[-1].casefold()
    names = {name for span in lines for name in first.storm_names(span.text)}
    has_note_scale = any(NOTE_SCALE.fullmatch(span.text) for span in lines)
    table = loss_table(lines, target, names)
    if table:
        return table
    options = [*isolated_options(lines, target, names, has_note_scale), *inherited_options(lines, target, names)]
    finances = [option for option in options if option[0]["kind"] == "financial"]
    if len(finances) == 1:
        return finances[0]
    if len(finances) > 1:
        return first.outcome("review", "multiple_scoped_financial_records")
    if original_record["action"] == "extract":
        evidence = original_record["evidence"]
        if original_record["kind"] == "financial":
            if EXPOSURE.search(evidence) or POOLED.search(evidence):
                return first.outcome("review", "unrealized_or_pooled_metric")
            if original_reason == "contextual_usd":
                amounts = valid_amounts(evidence)
                if not amounts:
                    return first.outcome("review", "non_total_denominator")
                if has_note_scale and any(not scaled(match) for match, _ in amounts):
                    return first.outcome("review", "unresolved_note_scale")
            metric = financial_role(evidence) if LOSS.search(evidence) or RECOVERY.search(evidence) else original_record["metric"]
            return {**original_record, "metric": metric}, original_reason, original_spans
        return original
    if len(options) == 1:
        return options[0]
    return original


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
    output = {"method": "contextual_rules_v2", "input_sha256": hashlib.sha256(source).hexdigest(),
              "predictions": predictions}
    args.output.write_bytes((json.dumps(output, indent=2, ensure_ascii=False) + "\n").encode())


if __name__ == "__main__":
    main()
