"""Compare storm loss amounts with explicit evidence of common reporting scope."""

import argparse
from decimal import Decimal
import json
from pathlib import Path
import re
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import method as frozen


NET_AFTER_AMOUNT = re.compile(
    rf"^\s+(?:of|in)\s+(?:(?:estimated|reported|ultimate|incurred|retained)\s+){{0,3}}"
    rf"net\s+(?:(?:estimated|catastrophe|incurred|ultimate|{frozen.EVENT_PHRASE})\s+){{0,3}}(?:loss(?:es)?|claims?)\b",
    re.I,
)
LINK = re.compile(rf"\b(?:from|due to|related to|attributed to|attributable to|for|resulting from|arising from|associated with|caused by)\s+({frozen.EVENT_PHRASE})\b", re.I)
PARTIAL = re.compile(
    r"\b(?:(?:mainly|primarily|chiefly|largely|partly|mostly|partially|principally)\s+"
    r"(?:attribut\w*|related|associated|due|driven|stem\w*|result\w*|reflect\w*)|"
    r"(?:due|attributable)\s+in part\s+to|at least in part|among other factors)\b",
    re.I,
)
OTHER_EVENT = re.compile(r"\b(?:Winter Storm|Typhoon|Cyclone|Tropical Depression)\s+[A-Z][a-z]+\b")
JOINT_CAUSE = re.compile(rf"\b(?:from|related to|attributed to|due to)\s+{frozen.EVENT_PHRASE}\s*[,]?\s+(?:and|along with|together with|plus)\s+(?!\$|USD\b)\w+", re.I)
RANGE_JOIN = re.compile(r"\s*(?:to|and|[–—-])\s*", re.I)
EXCLUDED = re.compile(
    r"\b(?:industry[- ]wide|industry gross|industry(?:’s|'s) loss|market losses|policy limits?|"
    r"reinsurance tower|reinstatement premiums?|written premiums?|ceded premiums?|insurance proceeds|"
    r"claims paid|losses paid|paid claims|paid losses|settlement(?:s| payments?)?|collateral|receivable|per (?:share|policy|claim)|"
    r"tax[- ]adjusted|after[- ]tax|net of taxes|not attributable|not related)\b", re.I,
)
CESSION = re.compile(r"\b(?:net of|after)\s+(?:(?:estimated|anticipated|expected)\s+)?reinsurance(?:\s+recover(?:y|ies))?\b", re.I)
INCLUSION = re.compile(r"\b(?:includes?|included|including|included in)\b", re.I)
FRONTING = re.compile(r"\b(?:(?:program services\s*(?:and|&)\s*(?:other\s+)?)?fronting (?:operations?|programs?)|program services operations?)\b", re.I)
SCOPE_LABEL = r"[A-Za-z][A-Za-z&'-]*(?:\s+[A-Za-z][A-Za-z&'-]*){0,3}"
SEGMENT = re.compile(rf"\b(?:in|for|within|under|by|at)\s+(?:(?:the|its|our)\s+)?({SCOPE_LABEL})\s+(segment|division|business unit|subsidiary|program|insurance operations)\b", re.I)
STANDALONE_SCOPE = re.compile(rf"(?:the\s+)?({SCOPE_LABEL})\s+(segment|division|business unit|subsidiary|program|insurance operations)\s*[.:;]?", re.I)
ISSUER_SCOPE = re.compile(r"\b(?:consolidated basis|consolidated (?:gross |net )?losses?|company[- ]wide|for all insurance lines|across all (?:insurance |business )?lines)\b", re.I)
REPORTING_SUBJECT = re.compile(r"\b(?:the company['’]s|company estimates|the company (?:estimates|incurred|recorded|reported))\b", re.I)
NAMED_ESTIMATE = re.compile(r"\bestimates?\s+for\s+([A-Z][A-Za-z.& -]{0,40})['’]s\s+(?:gross|net)\s+(?:ultimate\s+)?loss(?:es)?\b")
EARNINGS = {
    "net_income": re.compile(r"\bnet income(?:\s*\(loss\))?\b", re.I),
    "adjusted_ebitda": re.compile(r"\badjusted EBITDA\b", re.I),
    "underwriting_results": re.compile(r"\bunderwriting (?:income|results)\b", re.I),
    "operating_income": re.compile(r"\boperating income\b", re.I),
}


def problem(text, target):
    names = frozen.event_names(text)
    return bool((names and names != {target}) or frozen.MORE_STORMS.search(text) or OTHER_EVENT.search(text)
                or PARTIAL.search(text) or JOINT_CAUSE.search(text) or EXCLUDED.search(text) or frozen.FOREIGN.search(text)
                or frozen.COLLISION.search(text))


def scope_marker(report, quote, offset, earnings_prefix=None):
    """Use a named reporting unit, or matching explicitly stated reporting context."""
    url = report.get("url")
    context = report.get("scope_context") or ""
    inputs = ((offset, quote, "text"), (0, context, "scope_context"))
    scopes = {}
    for start, text, field in inputs:
        fronting = FRONTING.search(text)
        named = STANDALONE_SCOPE.fullmatch(text.strip()) if field == "scope_context" else None
        named = named or SEGMENT.search(text)
        if fronting:
            key = frozen.normalize(fronting.group()).casefold()
            scopes[key] = ("named_program_scope", frozen.evidence(start + fronting.start(), fronting.group(), field, url))
        if named and not (fronting and named.start() <= fronting.end() and fronting.start() <= named.end()):
            label = frozen.normalize(named[1] + " " + named[2]).casefold()
            local = text.find(named.group(), named.start())
            scopes[label] = ("named_segment_scope", frozen.evidence(start + local, named.group(), field, url))
    if len(scopes) > 1:
        return None
    if scopes:
        key, (kind, proof) = next(iter(scopes.items()))
        return {"key": key, "kind": kind, "proof": proof}

    for start, text, field in inputs:
        match = ISSUER_SCOPE.search(text)
        if match:
            return {"key": "issuer_wide", "kind": "explicit_issuer_wide",
                    "proof": frozen.evidence(start + match.start(), match.group(), field, url)}

    if earnings_prefix and INCLUSION.search(earnings_prefix):
        categories = [key for key, pattern in EARNINGS.items() if pattern.search(earnings_prefix)]
        if categories:
            return {"key": "earnings_context:" + "+".join(categories), "kind": "same_reported_earnings_measures",
                    "proof": frozen.evidence(offset, earnings_prefix, url=url),
                    "limit": "The stated earnings measures match. The excerpt supplies no independent segment allocation."}
    match = NAMED_ESTIMATE.search(quote) or REPORTING_SUBJECT.search(quote)
    if match:
        subject = match[1].casefold() if match.re is NAMED_ESTIMATE else "the_company"
        return {"key": "reported_subject:" + subject, "kind": "reported_subject",
                "proof": frozen.evidence(offset + match.start(), match.group(), url=url),
                "limit": "The comparison uses the reporting subject as named in the supplied text."}
    return None


def net_definition(quote, offset, url):
    explicit = CESSION.search(quote)
    if explicit:
        return {"kind": "net_of_reinsurance", "proof": frozen.evidence(offset + explicit.start(), explicit.group(), url=url)}
    return {"kind": "as_reported_net", "proof": None,
            "limit": "Net is the stated loss label. Reinsurance or tax treatment remains unverified."}


def decorate(candidate, report, scope, net_claim=None):
    ev = candidate["evidence"]
    ev["comparable_scope"] = scope
    if candidate["basis"] == "net":
        quote, offset = net_claim if net_claim else (ev["quote"], ev["start"])
        ev["net_definition"] = net_definition(quote, offset, report.get("url"))
    return candidate


def amount_first(report, target):
    url = report.get("url")
    for offset, text in frozen.clauses(report["text"]):
        if problem(text, target):
            continue
        amounts = list(frozen.MONEY.finditer(text))
        for i, amount in enumerate(amounts):
            tail = text[amount.end():]
            role = NET_AFTER_AMOUNT.match(tail)
            if not role or frozen.RANGE_PREFIX.search(text[:amount.start()]):
                continue
            if i and RANGE_JOIN.fullmatch(text[amounts[i - 1].end():amount.start()]):
                continue
            claim = text[amount.end():amounts[i + 1].start()] if i + 1 < len(amounts) else tail
            anchor = event_names_for_claim(claim, role.group())
            if anchor != {target} or frozen.ACTUAL_PERIOD.search(claim):
                continue
            prefix = text[:amount.start()]
            if frozen.ACTUAL_PERIOD.search(prefix) and not INCLUSION.search(prefix):
                continue
            unit = frozen.unit_for(report, amount, offset)
            if not unit:
                continue
            usd = frozen.value_of(amount, unit)
            if usd is None:
                continue
            scope = scope_marker(report, text, offset, prefix)
            lae = frozen.lae_status(claim)
            digits_after_decimal = len(amount["number"].partition(".")[2])
            rounding = Decimal(unit["factor"]).scaleb(-digits_after_decimal)
            source = {**frozen.evidence(offset, text, url=url),
                      "amount": frozen.evidence(offset + amount.start(), amount.group(), url=url),
                      "event": frozen.evidence(offset + amount.end(), claim, url=url), "unit": unit,
                      "lae": lae, "lae_evidence": frozen.evidence(offset + amount.end(), claim, url=url) if lae != "unstated" else None}
            candidate = {"usd": usd, "basis": "net", "lae": lae, "estimate": bool(frozen.ESTIMATE.search(claim)),
                         "rounding": rounding if frozen.AMBIGUOUS_ESTIMATE.search(prefix) else Decimal(0), "evidence": source}
            yield decorate(candidate, report, scope, (claim, offset + amount.end()))


def event_names_for_claim(claim, role):
    names = frozen.event_names(role)
    for match in LINK.finditer(claim):
        names |= frozen.event_names(match[1])
    return names


def candidates(report, target):
    shaped = list(amount_first(report, target))
    for candidate in frozen.candidates(report, target):
        ev = candidate["evidence"]
        coda = frozen.COMPONENTS.search(ev["quote"]) or frozen.COVERAGE_CODA.search(ev["quote"])
        statement = ev["quote"][:coda.start()] if coda else ev["quote"]
        if problem(statement, target):
            continue
        scope = scope_marker(report, statement, ev["start"])
        shaped.append(decorate(candidate, report, scope, (statement, ev["start"])))
    by_amount_offset = {}
    for row in shaped:
        ev = row["evidence"]
        by_amount_offset.setdefault((ev["amount"]["start"], row["basis"], row["usd"]), row)
    return list(by_amount_offset.values())


def comparable(earlier, later):
    if (earlier["basis"], earlier["lae"]) != (later["basis"], later["lae"]):
        return False
    before, after = earlier["evidence"], later["evidence"]
    left_scope, right_scope = before["comparable_scope"], after["comparable_scope"]
    if not left_scope or not right_scope or left_scope["key"] != right_scope["key"]:
        return False
    if earlier["basis"] == "gross":
        return earlier["estimate"] == later["estimate"]
    return before["net_definition"]["kind"] == after["net_definition"]["kind"]


def compare_pair(pair):
    """Return the frozen output shape, adding quote-based scope detail to evidence."""
    before, after = pair["before"], pair["after"]
    result = {"id": pair["id"], "status": "review", "before_usd": None, "after_usd": None,
              "basis": None, "delta_usd": None, "reason": None,
              "before_evidence": None, "after_evidence": None,
              "before_accession": before.get("accession"), "after_accession": after.get("accession"),
              "before_accepted_at_utc": before.get("accepted_at_utc"), "after_accepted_at_utc": after.get("accepted_at_utc")}
    start, end = frozen.accepted_at(before), frozen.accepted_at(after)
    if not start or not end or start.utcoffset() is None or end.utcoffset() is None or start >= end:
        return {**result, "reason": "invalid_or_unordered_acceptance"}
    target = pair["event"].split()[-1].casefold()
    left, right = candidates(before, target), candidates(after, target)
    if not left or not right:
        return {**result, "reason": "insufficient_explicit_storm_loss_or_unit_evidence"}
    possible = [(earlier, later) for earlier in left for later in right if comparable(earlier, later)]
    if not possible:
        return {**result, "reason": "unconfirmed_comparable_scope_or_loss_basis"}
    if len(possible) != 1 or len(left) != 1 or len(right) != 1:
        return {**result, "reason": "multiple_plausible_loss_amounts_or_scopes"}
    earlier, later = possible[0]
    delta = later["usd"] - earlier["usd"]
    if delta and abs(delta) < max(earlier["rounding"], later["rounding"]) / 2:
        return {**result, "reason": "difference_within_approximate_printed_precision"}
    return {**result, "status": "revised" if delta else "repeated", "before_usd": earlier["usd"],
            "after_usd": later["usd"], "basis": earlier["basis"], "delta_usd": delta,
            "reason": "matching_source_attributed_amounts_and_reported_scope",
            "before_evidence": earlier["evidence"], "after_evidence": later["evidence"]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    cases = json.loads(args.source.read_bytes())
    result = [compare_pair(pair) for pair in cases]
    args.output.write_bytes((json.dumps(result, indent=2, ensure_ascii=False) + "\n").encode("utf-8"))


if __name__ == "__main__":
    main()
