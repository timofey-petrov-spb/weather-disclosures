"""Withhold a proposed monetary amount when its cited causes are inseparable.

Run: python Attribution/check.py source-pack.json joint-attribution.json
Rows may supply proposed USD endpoints. Otherwise the frozen contextual rules
produce the candidate. A clear check is not positive verification.
"""

import argparse
import hashlib
import json
from pathlib import Path
import re
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from extract_context import EVENT_LABEL, lines_of_excerpt, money_terms, outcome
from extract_context_v2 import clauses
from extract_context_v3 import extract
from verify_evidence import verify


CAUSE = re.compile(
    r"\b(?:attribut(?:ed|able) to|due (?:in part )?to|because of|as a result of|result(?:s|ed|ing) from|"
    r"caused by|driven by|stemming from|related to|associated with|owing to|reflect(?:s|ed|ing))\b", re.IGNORECASE,
)
EFFECT = re.compile(r"\b(?:jointly )?(?:caused|led to|drove|resulted in|accounted for|reduced|increased|cost)\b", re.IGNORECASE)
JOIN = re.compile(r"\b(?:and|as well as|along with|together with|coupled with|combined with|plus)\b", re.IGNORECASE)
CONTINUATION = re.compile(r"^(?:[,\s]*)(?:and\b|along with\b|together with\b|as well as\b)", re.IGNORECASE)
ANAPHORIC = re.compile(r"^(?:this|the)\s+(?:decline|decrease|increase|change|loss|impact|reduction)\s+(?:was|is|reflects|resulted)\b", re.IGNORECASE)
QUALIFIER = re.compile(r"\b(?:in part|partly attributable|partially attributable|among other factors)\b", re.IGNORECASE)
INDEPENDENT = re.compile(r"\b(?:separately|independently|unrelated to (?:the|this) storm|in a separate item)\b", re.IGNORECASE)
DRIVER = re.compile(
    r"\b(?:tariffs?|import duties|trade (?:restrictions?|barriers?)|labor (?:strikes?|disputes?|shortages?)|"
    r"(?:equipment|mechanical) failures?|supplier (?:outages?|disruptions?|shortages?)|"
    r"inflation|(?:weaker|lower|soft(?:er)?|reduced|falling) (?:consumer |customer )?demand|"
    r"(?:foreign )?(?:exchange|currency) (?:rates?|fluctuations?|movements?|headwinds?)|"
    r"(?:higher|rising|increased) (?:input|commodity|labor|raw material|energy) (?:prices?|costs?)|"
    r"market (?:competition|conditions)|(?:routine|scheduled|planned) maintenance)\b", re.IGNORECASE,
)
STORMS = re.compile(rf"\b{EVENT_LABEL}\b")
FROM = re.compile(r"\bfrom\b", re.IGNORECASE)


def regions(excerpt):
    """Keep contiguous clauses separate; join only an explicit cross-line continuation."""
    current = []
    for clause in clauses(lines_of_excerpt(excerpt)):
        begins_with_cause = (cause := CAUSE.search(clause.text)) and cause.start() == 0
        if current:
            previous = current[-1]
            gap = excerpt[previous.start + len(previous.text):clause.start]
            crosses_line = "\n" in gap and ";" not in gap and not previous.text.endswith((".", "?", "!"))
            anaphoric_cause = ANAPHORIC.match(clause.text) and CAUSE.search(clause.text) and not list(money_terms(clause.text))
            if (crosses_line and (begins_with_cause or CONTINUATION.match(clause.text))) or anaphoric_cause:
                current.append(clause)
                continue
            yield current
        current = [clause]
    if current:
        yield current


def linked(text, amount, driver, all_amounts):
    """Check direct amount ownership without crossing another amount or a joint list."""
    subject_first = driver.end() <= amount.start()
    start, end = (driver.end(), amount.start()) if subject_first else (amount.end(), driver.start())
    if start > end or any(start <= other.start() < end for other in all_amounts):
        return False
    separator = text[start:end]
    if JOIN.search(separator):
        return False
    return bool(EFFECT.search(separator) if subject_first else (CAUSE.search(separator) or FROM.search(separator)))


def joint_reason(text, currency, target):
    amounts = [match for match, _ in money_terms(text)]
    storms = list(STORMS.finditer(text))
    targets = [storm for storm in storms if storm[1].casefold() == target]
    alternatives = list(DRIVER.finditer(text)) + [storm for storm in storms if storm[1].casefold() != target]
    for storm in targets:
        for driver in alternatives:
            if storm.start() < driver.end() and driver.start() < storm.end():
                continue
            left, right = sorted((storm, driver), key=lambda match: match.start())
            connector = text[left.end():right.start()]
            if not JOIN.search(connector) or INDEPENDENT.search(connector):
                continue
            before, after = text[:left.start()], text[right.end():]
            if not (CAUSE.search(before) or EFFECT.search(after) or CAUSE.search(connector)):
                continue
            other_amounts = [amount for amount in amounts if amount.span() != currency.span()]
            if linked(text, currency, driver, amounts) and any(linked(text, amount, storm, amounts) for amount in other_amounts):
                return "amount_attributed_to_other_driver"
            if any(linked(text, amount, driver, amounts) for amount in other_amounts) and linked(text, currency, storm, amounts):
                continue
            return "mixed_causes_without_storm_allocation"
    if targets and CAUSE.search(text) and QUALIFIER.search(text):
        return "partial_attribution_without_storm_allocation"
    if not targets and any(linked(text, currency, driver, amounts) for driver in alternatives):
        return "amount_attributed_to_other_driver"
    return None


def check(case, proposed):
    """Return a mixed-cause objection and source spans for one monetary candidate."""
    if not isinstance(proposed, dict) or proposed.get("action", "extract") != "extract":
        return False, "no_monetary_candidate", []
    low, high = proposed.get("lower_usd"), proposed.get("upper_usd")
    if type(low) is not int or type(high) is not int:
        return False, "no_monetary_candidate", []
    excerpt = case["text"]
    target = case["event"].split()[-1].casefold()
    if not any(storm[1].casefold() == target for storm in STORMS.finditer(excerpt)):
        return False, "no_local_target_anchor", []
    evidence = proposed.get("evidence")
    matches = []
    for region in regions(excerpt):
        text = " ".join(span.text for span in region)
        for currency, endpoints in money_terms(text):
            if endpoints == (low, high):
                exact_quote = isinstance(evidence, str) and bool(evidence) and any(evidence in span.text for span in region)
                matches.append((text, currency, region, exact_quote))
    if any(item[-1] for item in matches):
        matches = [item for item in matches if item[-1]]
    objections = [(joint_reason(text, currency, target), region) for text, currency, region, _ in matches]
    reasons = [(reason, region) for reason, region in objections if reason]
    if reasons and len(reasons) == len(matches):
        reason, region = reasons[0]
        return True, reason, [span.as_record() for span in region]
    return False, "no_joint_cause_objection" if matches else "no_matching_printed_amount", []


def run(sources, model=None):
    for case in sources:
        prior_ok = None
        if "proposed" in case:
            candidate = case["proposed"]
            record = None
        elif model is not None:
            candidate = model[case["id"]]
            prior_ok, _, _ = verify(case, candidate)
            record = candidate if prior_ok else None
        else:
            record, _, _ = extract(case)
            candidate = record
        needs_review, reason, spans = check(case, candidate)
        if needs_review:
            record, _, _ = outcome("review", reason)
        yield {"id": case["id"], "needs_review": needs_review, "reason": reason,
               "source_spans": spans, "record": record, "prior_evidence_pass": prior_ok}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--proposals", type=Path, help="Optional prior model predictions with the same source hash")
    args = parser.parse_args()
    raw = args.source.read_bytes()
    fingerprint = hashlib.sha256(raw).hexdigest()
    cases = json.loads(raw)
    if isinstance(cases, dict):
        cases = cases["items"]
    model = None
    if args.proposals:
        data = json.loads(args.proposals.read_bytes())
        if data["input_sha256"] != fingerprint:
            raise ValueError("Proposals refer to a different source pack")
        model = {item["id"]: item["record"] for item in data["predictions"]}
        if model.keys() != {case["id"] for case in cases}:
            raise ValueError("Proposals and source case identifiers differ")
    output = {"method": "joint_cause_check", "input_sha256": fingerprint,
              "predictions": list(run(cases, model))}
    args.output.write_bytes((json.dumps(output, indent=2, ensure_ascii=False) + "\n").encode())


if __name__ == "__main__":
    main()
