"""Verify fixed extraction proposals against the original excerpt."""

import argparse
import hashlib
import json
from pathlib import Path
import re

from pilot import FIELDS, FINANCIAL, METRIC_RULES, validate, usd


AMOUNT = r"(?:[0-9]{1,3}(?:,[0-9]{3})+|[0-9]+)(?:\.[0-9]+)?\b"
UNIT = r"(?:billion|million|thousand)\b"
MONEY = re.compile(
    rf"(?<![\w$−-])(?:US[ \t]*)?\$[ \t]*(?P<low>{AMOUNT})"
    rf"(?:[ \t]+(?P<low_unit>{UNIT}))?"
    rf"(?:[ \t]*(?P<join>to\b|and\b|[–—-])[ \t]*\$?[ \t]*(?P<high>{AMOUNT})"
    rf"(?:[ \t]+(?P<high_unit>{UNIT}))?)?",
    re.IGNORECASE,
)
NUMBER_AFTER_RANGE = re.compile(r"\s*(?:to\b|and\b|[–—-])\s*\$?\s*-?\d", re.IGNORECASE)
NON_USD_OR_PER_UNIT = re.compile(
    r"\s*(?:CAD\b|AUD\b|NZD\b|SGD\b|HKD\b|MXN\b|"
    r"Canadian dollars\b|Australian dollars\b|per\s+(?:share|customer|claim|unit)\b|%|[.,]\d)",
    re.IGNORECASE,
)
OUT_OF_SCOPE = re.compile(
    r"\b(?:donat\w*|charit\w*|philanthrop\w*|red cross|"
    r"industry[- ]wide|aggregate limit)\b",
    re.IGNORECASE,
)
STORM_NAME = r"[A-Z][a-z]+(?:-[A-Z][a-z]+)*"
STORM_LIST = re.compile(
    rf"\b(?:[Hh]urricanes?|[Tt]ropical [Ss]torms?|[Ss]uperstorms?)\s+"
    rf"({STORM_NAME}(?:(?:,\s*(?:and\s+)?|\s+(?:and|or)\s+)"
    rf"(?:(?:[Hh]urricane|[Tt]ropical [Ss]torm)\s+)?{STORM_NAME})*)"
)


def printed_usd(line):
    """Return exact dollar ranges and points in an original source line."""
    for match in MONEY.finditer(line):
        remainder = line[match.end():]
        if NUMBER_AFTER_RANGE.match(remainder) or NON_USD_OR_PER_UNIT.match(remainder):
            continue
        low, low_unit, high, high_unit = (
            match[k] for k in ("low", "low_unit", "high", "high_unit")
        )
        if high is not None:
            if match["join"].casefold() == "and" and not re.search(
                r"\bbetween\s*$", line[:match.start()], re.IGNORECASE
            ):
                continue
            yield usd(low, low_unit or high_unit), usd(high, high_unit)
        else:
            value = usd(low, low_unit)
            yield value, value


def verify(case, record):
    """Return a verdict, reason and exact source spans without changing claim fields."""
    if not isinstance(record, dict) or set(record) != {*FIELDS, "evidence"}:
        return False, "invalid_structure", []
    excerpt = case["text"]
    if record["action"] != "extract":
        valid = validate(record, excerpt)
        return valid, "valid_non_extract" if valid else "invalid_structure", []
    if not isinstance(record["evidence"], str):
        return False, "invalid_structure", []

    lines = [line.strip() for line in excerpt.splitlines() if line.strip()]
    names = {
        name.casefold()
        for line in lines
        for mention in STORM_LIST.findall(line)
        for name in re.findall(STORM_NAME, mention)
        if name != "Hurricane"
    }
    target = case["event"].split()[-1].casefold()
    if names != {target}:
        return False, "ambiguous_or_missing_storm", []
    event_pattern = re.compile(rf"\b{re.escape(target)}\b", re.IGNORECASE)

    if record["kind"] == "operational":
        if validate(record, excerpt):
            return True, "literal_operational_evidence", [record["evidence"].strip()]
        return False, "invalid_operational_evidence", []

    # Validate the proposal shape independently of its quotation. The dollar
    # amounts and source spans below must then be supported by the excerpt.
    if not validate({**record, "evidence": "X"}, "X"):
        return False, "invalid_structure", []
    wanted = record["lower_usd"], record["upper_usd"]
    metric_rules = dict(METRIC_RULES)
    metric = metric_rules.get(record["metric"], FINANCIAL)
    for idx, line in enumerate(lines):
        if list(printed_usd(line)) != [wanted]:
            continue
        # A heading or an immediately preceding sentence can supply context.
        # Keep distinct lines as distinct spans because a break can mark a gap.
        context = lines[max(0, idx-2):idx+1]
        metric_context = " ".join(context[-2:])
        if (any(event_pattern.search(part) for part in context)
                and not any(list(printed_usd(part)) for part in context[:-1])
                and metric.search(metric_context)
                and not OUT_OF_SCOPE.search(" ".join(context))):
            return True, "documented_usd", context
    return False, "unsupported_usd_or_context", []


def evaluate(cases, predictions, reference):
    if len(cases) != len({case["id"] for case in cases}):
        raise ValueError("Duplicate case ID")
    details = []
    for case, prediction, gold in zip(cases, predictions, reference, strict=True):
        if not case["id"] == prediction["id"] == gold["id"]:
            raise ValueError("Cases, predictions and reference are not aligned")
        record = prediction["record"]
        proposed = isinstance(record, dict) and record.get("action") == "extract"
        correct = proposed and all(record.get(k) == gold[k] for k in FIELDS)
        old_valid = validate(record, case["text"])
        new_valid, reason, spans = verify(case, record)
        details.append({
            "id": case["id"], "target_impact": gold["action"] == "extract",
            "target_financial": gold["kind"] == "financial", "proposed": proposed,
            "exact_if_accepted": correct, "legacy_accept": proposed and old_valid,
            "grounded_accept": proposed and new_valid, "reason": reason, "source_spans": spans,
        })

    def counts(field):
        accepted = [item for item in details if item[field]]
        correct = [item for item in accepted if item["exact_if_accepted"]]
        return {
            "automatic_extractions": len(accepted),
            "correct_automatic_extractions": len(correct),
            "incorrect_automatic_extractions": len(accepted) - len(correct),
            "correct_financial_extractions": sum(item["target_financial"] for item in correct),
            "rejected_extraction_proposals": sum(item["proposed"] for item in details) - len(accepted),
        }

    return {
        "excerpts": len(details), "impact_targets": sum(item["target_impact"] for item in details),
        "financial_targets": sum(item["target_financial"] for item in details),
        "legacy": counts("legacy_accept"), "grounded": counts("grounded_accept"),
        "by_item": details,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("source", "predictions", "reference", "output"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    source = args.source.read_bytes()
    predictions = json.loads(args.predictions.read_bytes())
    if hashlib.sha256(source).hexdigest() != predictions["input_sha256"]:
        raise ValueError("Predictions were generated from a different source pack")
    result = evaluate(json.loads(source), predictions["predictions"], json.loads(args.reference.read_bytes()))
    args.output.write_bytes((json.dumps(result, indent=2, ensure_ascii=False) + "\n").encode())


if __name__ == "__main__":
    main()
