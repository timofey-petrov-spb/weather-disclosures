"""Extend the frozen reader with operation-state and financial-role checks.

Run: python extract_context_v3.py source-pack.json context_v3_predictions.json
Score: python pilot.py score reference.json context_v3_predictions.json context_v3_score.json
"""

import argparse
import hashlib
import json
from pathlib import Path
import re

import extract_context as first
import extract_context_v2 as accounting
from pilot import validate


NET_ADJUSTMENT = re.compile(
    r"\b(?:net of|after deducting|less)\s+(?:(?:the|any|expected|estimated|projected|applicable|anticipated)\s+)*"
    r"(?:business interruption\s+)?insurance\s+(?:reimbursements?|proceeds|recover(?:y|ies)|receivables?)\b",
    re.IGNORECASE,
)
CASH_FLOW = re.compile(r"\b(?:DCF|(?:distributable|operating|free) cash flows?)\b", re.IGNORECASE)
UPPER_BOUND = re.compile(r"\b(?:up to|no more than|at most|not exceed|capped at)\s+(?:approximately\s+)?(?:US\s*)?\$", re.IGNORECASE)
INDUSTRY_ONLY = re.compile(r"\b(?:industry[- ]wide|sector[- ]wide|nationwide|(?:industry|sector) (?:output|production|losses|volumes))\b", re.IGNORECASE)
UNRELATED = re.compile(r"\b(?:unrelated to|independent of|separate from|for (?:routine|scheduled|planned) maintenance)\b", re.IGNORECASE)
COMPARISON = re.compile(r"\b(?:compared (?:with|to)|unlike|in contrast to)\b", re.IGNORECASE)
NO_DISRUPTION = re.compile(
    r"\b(?:never|not|no)\s+(?:(?:actually|materially|significantly|been|experience[ds]?|be|any)\s+)*"
    r"(?:clos\w*|shut(?:[ -]?down)?|reduc\w*|suspend\w*|disrupt\w*|interrup\w*|curtail\w*|loss)\b|"
    r"\b(?:avoided|avoiding|cancell?ed|rescinded)\s+(?:an?\s+|the\s+)?(?:clos\w*|shutdown|suspension|disruption)\b|"
    r"\b(?:closure|shutdown|reduction|suspension)\b[^.;]{0,120}\b(?:avoided|cancell?ed|rescinded)\b", re.IGNORECASE,
)
POSSIBLE_DISRUPTION = re.compile(
    r"\b(?:would|could|may|might|will|can)\s+(?:be\s+)?(?:clos\w*|shut|reduc\w*|suspend\w*|curtail\w*|disrupt\w*)\b|"
    r"\b(?:planned|proposed|expected|forecast|scheduled|anticipat\w*)\s+(?:to\s+(?:be\s+)?)?"
    r"(?:clos\w*|shut\w*|reduc\w*|suspend\w*|curtail\w*|disrupt\w*)\b|"
    r"\b(?:subject to|at risk of|plans? for|announced plans to)\s+(?:an?\s+|the\s+)?(?:clos\w*|shutdown|reduc\w*|suspend\w*|disrupt\w*)\b",
    re.IGNORECASE,
)
SITE = r"(?:plants?|facilit(?:y|ies)|stores?|sites?|factories|factory|terminals?|ports?|locations?|branches|warehouses?|manufacturing operations?)"
RECORDED_STATE = re.compile(
    rf"\b{SITE}\b[^;.!?]{{0,150}}\b(?:was|were|is|are|had been|has been|have been|remained)\s+"
    r"(?:(?:temporarily|partially|fully|previously|briefly)\s+)*"
    r"(?:clos(?:ed|ing)|shut[ -]?down|suspend(?:ed|ing)|taken off[- ]?line|out of service)\b|"
    rf"\b(?:temporarily )?(?:closed|shut down|suspended)\b\s+(?:operations at\s+)?"
    rf"(?:its|our|both|the company's)\s+[^;.!?]{{0,75}}\b{SITE}\b|"
    r"\b(?:production|output|throughput|operating capacity)\b[^;!?]{0,100}\b"
    r"(?:(?:was|were|had been|has been|have been)\s+(?:temporarily\s+)?(?:reduced|curtailed|interrupted|suspended)|"
    r"declined|decreased|fell|dropped)\b", re.IGNORECASE,
)
THIRD_PARTY_OPERATIONS = re.compile(r"\b(?:industry peers?|competitors?|other companies|suppliers?|customers?)['’]s?\s+[^.;]{0,40}\b(?:production|output|operations|facilit(?:y|ies)|plants?)\b", re.IGNORECASE)
IMPACT_ANCHOR = re.compile(
    rf"\b(?:impacts?|effects?)\s+(?:of|from)\s+{first.EVENT_LABEL}\b|"
    rf"\b(?:factor|event)\s+(?:affecting|that affected)\b[^;.!?]{{0,90}}\bwas\s+{first.EVENT_LABEL}\b", re.IGNORECASE,
)
ANAPHORIC = re.compile(r"\b(?:because of|due to|as a result of|in response to)\s+(?:the|this)\s+(?:storm|hurricane)\b", re.IGNORECASE)
RECORDED_DELAY = re.compile(r"\b(?:was|were|had been|has been|have been)\s+(?:delayed|postponed|deferred|rescheduled)\b", re.IGNORECASE)
STORM_CAUSE = re.compile(rf"\b(?:caused by|forced by|owing to|attributed to|in response to)\s+{first.EVENT_LABEL}\b", re.IGNORECASE)


def doubtful_operations(text):
    disqualified = any(pattern.search(text) for pattern in (
        INDUSTRY_ONLY, NO_DISRUPTION, UNRELATED, THIRD_PARTY_OPERATIONS,
    ))
    actual_delivery_delay = RECORDED_DELAY.search(text) and accounting.DELIVERY.search(text)
    return disqualified or (not actual_delivery_delay and bool(POSSIBLE_DISRUPTION.search(text)))


def stress_operations(lines, target):
    """Keep the realized operating statement and the nearest explicit event anchor."""
    history = []
    for clause in accounting.clauses(lines):
        text = clause.text
        names = first.storm_names(text)
        if RECORDED_STATE.search(text) and not doubtful_operations(text) and not COMPARISON.search(text):
            causal = first.DIRECT_CAUSE.search(text) or accounting.NAMED_DISRUPTION.search(text) or STORM_CAUSE.search(text)
            if names == {target} and causal:
                yield first.outcome("extract", "observed_operations_explicit_storm", [clause], kind="operational",
                                    metric="operational_disruption", evidence=clause)
            if not names:
                for prior, prior_names in reversed(history[-2:]):
                    if not prior_names:
                        continue
                    anchor_ok = first.HEADING.fullmatch(prior.text) or IMPACT_ANCHOR.search(prior.text)
                    if prior_names == {target} and (anchor_ok or ANAPHORIC.search(text)):
                        yield first.outcome("extract", "observed_operations_anchored_context", [prior, clause], kind="operational",
                                            metric="operational_disruption", evidence=clause)
                    break
        history.append((clause, names))


def revised_financial_role(record):
    evidence = record["evidence"]
    adjustment = NET_ADJUSTMENT.search(evidence)
    if not adjustment or record["metric"] != "insurance_recovery":
        return record
    primary = evidence[:adjustment.start()]
    if accounting.RECOVERY.search(primary):
        return record
    metric = "financial_impact" if CASH_FLOW.search(primary) else accounting.financial_role(primary)
    return {**record, "metric": metric}


def extract(case):
    previous = accounting.extract(case)
    record, reason, spans = previous
    if reason in {"no_target_event", "explicitly_excluded_impact", "unresolved_legal_claim"}:
        return previous
    if record["action"] == "extract":
        evidence = record["evidence"]
        if record["kind"] == "financial":
            if INDUSTRY_ONLY.search(evidence) or UNRELATED.search(evidence):
                return first.outcome("ignore", "non_issuer_or_unrelated_financial_figure")
            if UPPER_BOUND.search(evidence):
                return first.outcome("review", "upper_bound_is_not_an_exact_point")
            updated = revised_financial_role(record)
            if updated != record:
                return updated, "primary_measure_before_insurance_offset", spans
            return previous
        if doubtful_operations(evidence):
            return first.outcome("ignore", "unobserved_or_non_issuer_operations")
        return previous
    target = case["event"].split()[-1].casefold()
    options = list(stress_operations(first.lines_of_excerpt(case["text"]), target))
    if len(options) == 1:
        return options[0]
    if options:
        return first.outcome("review", "multiple_observed_operating_impacts")
    return previous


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
    result = {"method": "contextual_rules_v3", "input_sha256": hashlib.sha256(source).hexdigest(),
              "predictions": predictions}
    args.output.write_bytes((json.dumps(result, indent=2, ensure_ascii=False) + "\n").encode())


if __name__ == "__main__":
    main()
