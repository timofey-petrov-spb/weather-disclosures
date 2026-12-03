"""Match a disclosed, issuer-level storm loss to its own amount, basis and reporting period."""
from datetime import date
from decimal import Decimal
from pathlib import Path
import re
import sys

from lxml import html

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import narrative as base


STORM = re.compile(r"\b(?:hurricane|tropical storm|typhoon|cyclone)\s+[a-z]+\b", re.I)
MONEY = re.compile(r"(?<![\w(])" + base.MONEY, re.I)
MEASURE = re.compile(
    r"\b(?:(?P<basis>gross|net)\s+(?:of reinsurance\s+)?(?:estimated\s+|incurred\s+|ultimate\s+)?)?"
    r"(?:(?:insured|catastrophe|catastrophic|cat|storm|hurricane|insurance|incurred|ultimate|estimated)\s+){0,3}"
    r"(?:loss(?:es)?|claims?)(?:\s+(?:and|&)\s+(?:LAE|(?:loss\s+)?(?:adjustment\s+|settlement\s+)?expenses?))?\b", re.I)
EXPLICIT_BASIS = re.compile(r"\b(?P<net>net of|after)\s+(?:(?:applicable|ceded)\s+)?reinsurance(?:\s+(?:recoveries|recoverables))?\b|"
                            r"\b(?P<gross>gross of|before)\s+(?:ceded\s+)?reinsurance\b", re.I)
GROUP = re.compile(r"\b(?:the company|the group|we|our company|our group)\s+(?:also\s+)?"
                   r"(?:experienced|recorded|incurred|estimated|recogniz(?:ed|es)|reported|sustained|had|suffered|absorbed|estimates?)\b|"
                   r"\bon a consolidated basis\b|\b(?:our|consolidated|company.wide|group.wide)\s+(?:net|gross)\s+"
                   r"(?:(?:catastrophe|incurred|ultimate|insured)\s+)*loss|\b(?:to|for) (?:us|the (?:company|group))\b", re.I)
GROUP_TABLE = re.compile(r"\b(?:following|accompanying)\s+table\s+(?:summarizes?|shows?|presents?)\s+"
                         r"(?:our|the company.s|(?:the )?consolidated)\s+(?:consolidated\s+)?(?:financial\s+)?results\b|"
                         r"\bconsolidated (?:results of operations|underwriting results)\b", re.I)
SEGMENT = re.compile(r"\b(?:segments?|divisions?|subsidiar(?:y|ies)|business units?|lines? of business)\b", re.I)
WRONG_METRIC = re.compile(r"\bindustry\b|\b(?:profit|revenue|income|earnings|premiums?|recoverables?|recoveries|"
                          r"reserves?|cash|paid|reimbursements?|deductible|retention|limit|benefits?|property value|"
                          r"estimates? (?:rose|fell|increased|decreased) by|increase in|decrease in)\b|"
                          r"after[- ]tax|net of (?:tax|premiums?)|per share|\bceded losses\b", re.I)
APPROX_RANGE = re.compile(r"\b(?:up to|at least|at most|more than|less than|over|under|between|"
                          r"could exceed|maximum of|minimum of|in excess of|nearly)\s*$|[-–—]\s*$", re.I)
UNSUPPORTED = re.compile(r"\b(?:combined|collectively|several (?:storms|events)|including but not limited to|"
                         r"multiple events|together with|modeled|modelled|scenario|(?:hard|difficult) to estimate)\b", re.I)
EXTRA_PERIL = re.compile(r"^\s*(?:,|\band\b|\bor\b)\s*(?:and\s+|the\s+)?"
                         r"(?:other|(?:storm|earthquake|wildfire|flood|wind|hurricane|typhoon|tropical storm)s?|[A-Z][a-z]+)\b")
COMPARISON = re.compile(r"\s*;\s*|,\s*(?:while|whereas)\s+|"
                        r"\s+(?:compared (?:to|with)|versus|and|while|whereas)\s+(?=(?:US\s*\$|\$|USD\s+)\s*\d)", re.I)
YEAR = re.compile(r"\b(?:in|for(?: the)? (?:accident |calendar |fiscal )?year(?: of)?|during(?: the year)?)\s+(20\d{2}|19\d{2})\b", re.I)
POINTS = re.compile(r"\s*\(\s*\d+(?:\.\d+)?\s*(?:points?|%)\s*\)\s*", re.I)
LINK = re.compile(r"\b(?:for|from|of|due to|as a result of|attributable to|related to|arising from|"
                  r"associated with|resulting from|caused by|in connection with|in respect of|with respect to|"
                  r"resulted in|caused|generated|accounted for|contributed|produced)\b", re.I)


def report_currency(doc):
    for node in doc.xpath(base.CURRENCY_BLOCKS):
        if base.hidden(node):
            continue
        text = base.visible(node)
        hit = base.REPORT_USD.search(text)
        if hit:
            return base.proof(node, hit[0])
    # Consolidated statement currency is stronger evidence than an unrelated USD derivative.
    assets = doc.xpath("//*[@name='us-gaap:Assets' or @name='ifrs-full:Assets']")
    refs = {a.get("unitref") for a in assets if a.get("unitref") and not base.hidden(a)}
    units = {u.get("id"): u for u in doc.xpath("//*[local-name()='xbrli:unit']")}
    if len(refs) == 1:
        unit = units.get(next(iter(refs)))
        if unit is not None and base.visible(unit).lower() == "iso4217:usd":
            return base.proof(unit, base.visible(unit))
    return None


def read_period(clause, end, form):
    periods = [*base.PERIOD.finditer(clause), *base.QUARTER.finditer(clause)]
    if periods:
        windows = [base.period_in(m[0], end) for m in periods]
        if not all(windows) or len({w[0] for w in windows}) != 1:
            return None
        return windows[0][0], periods[0]
    years = list(YEAR.finditer(clause))
    if (form == "10-K" and end.month == 12 and end.day == 31 and years
            and {int(m[1]) for m in years} == {end.year}):
        return date(end.year, 1, 1), years[0]
    return None


def clauses(text):
    for start, sentence in base.sentence_ranges(text):
        begin = 0
        for match in COMPARISON.finditer(sentence):
            yield start + begin, sentence[begin:match.start()]
            begin = match.end()
        yield start + begin, sentence[begin:]


def assertion(node, text, offset, clause, event, meta, scope, currency, dated_heading):
    storms = list(STORM.finditer(clause))
    if len(storms) != 1 or storms[0][0].casefold() != event.casefold():
        return None
    storm = storms[0]
    if (base.UNASSERTED.search(clause) or base.FOREIGN.search(clause) or WRONG_METRIC.search(EXPLICIT_BASIS.sub(" ", clause))
            or SEGMENT.search(clause) or UNSUPPORTED.search(clause) or re.search(r"\b(?:and|or)\s+other\b", clause, re.I)
            or EXTRA_PERIL.match(clause[storm.end():]) or re.search(
                r"\b(?:earthquake|flood|wildfire|windstorm|tornado|freeze|other events?)s?\s+(?:and|or)\s+$",
                clause[:storm.start()], re.I)):
        return None
    amounts = list(MONEY.finditer(clause))
    if len(amounts) != 1:
        return None
    amount = amounts[0]
    if (APPROX_RANGE.search(clause[:amount.start()]) or re.match(r"\s*(?:%|percent|per\b|[kmb]\b|[mb]n\b|millions?|thousands?|billions?|to\s+\$|[-–—])", clause[amount.end():], re.I)
            or (not currency and amount["symbol"].strip() == "$")):
        return None
    # Anchor the economic measure to the amount. A loss ratio or the amount excluded
    # from that ratio must remain distinguishable.
    measures = [m for m in MEASURE.finditer(clause)
                if not re.match(r"\s+(?:ratio|rate|frequency|reserve)\b", clause[m.end():], re.I)]
    if len(measures) != 1:
        return None
    measure = measures[0]
    magnitude_gap = (clause[amount.end():measure.start()] if amount.start() < measure.start()
                     else clause[measure.end():amount.start()])
    if len(magnitude_gap) > 160 or "%" in POINTS.sub(" ", magnitude_gap):
        return None
    nearest = min((amount, measure), key=lambda m: min(abs(storm.start() - m.end()), abs(m.start() - storm.end())))
    if storm.end() <= nearest.start():
        tie = clause[storm.end():nearest.start()]
        if not re.match(r"^\s*[,:(–-]?\s*(?:(?:in |during )?(?:19|20)\d{2}\s+)?(?:was|were|is|had|"
                        r"of|resulted|caused|generated|produced|accounted|contributed|led|represented|"
                        r"losses?|net|gross|cost|brought|totalled|totaled)\b", tie + " " + nearest[0], re.I):
            return None
    elif not LINK.search(clause[nearest.end():storm.start()]):
        return None
    # Stop unrelated clauses from using just a shared hurricane name or year.
    order = sorted((storm, amount, measure), key=lambda m: m.start())
    for first, last in zip(order, order[1:]):
        gap = clause[first.end():last.start()]
        if re.search(r"[;!?]|\b(?:however|although|while|but|whereas|unrelated|excluding .+ from)\b", gap, re.I) or len(gap) > 165:
            return None
    basis = measure["basis"]
    explicit = list(EXPLICIT_BASIS.finditer(clause))
    labels = ({basis.lower()} if basis else set()) | {"net" if m["net"] else "gross" for m in explicit}
    if len(labels) != 1:
        return None
    if basis:
        basis_span = base.span(node, text, offset + measure.start("basis"), len(basis))
    else:
        basis_span = base.span(node, text, offset + explicit[0].start(), len(explicit[0][0]))
    window = read_period(clause, date.fromisoformat(meta["report_date"]), meta["form"])
    if window:
        period_start, dated = window
        period_proof = base.span(node, text, offset + dated.start(), len(dated[0]))
    elif dated_heading and not re.search(r"\b(?:19|20)\d{2}\b|\b(?:prior|previous|last|earlier) (?:year|quarter|period)\b", clause, re.I):
        period_start, period_proof = dated_heading
    else:
        return None
    value = Decimal(amount["number"].replace(",", "")) * base.SCALES[amount["scale"].lower() if amount["scale"] else None]
    if value != value.to_integral_value():
        return None
    evidence = {k: base.span(node, text, offset + m.start(), len(m[0])) for k, m in
                (("amount", amount), ("measure", measure), ("event", storm))}
    evidence["period"] = period_proof
    evidence.update(basis=basis_span, scope=scope, unit=evidence["amount"])
    if currency:
        evidence["reporting_currency"] = currency
    measure_key = base.METRIC if re.search(r"\b(?:LAE|expenses?)\b", measure[0], re.I) else "reported_catastrophe_losses"
    return {"event": event, "footprint": "event", "entity_scope": "consolidated", "measure": measure_key,
            "basis": labels.pop(), "period_start": period_start.isoformat(), "period_end": meta["report_date"],
            "usd": int(value), "source_kind": "dated_loss_prose", "evidence": evidence}


def locate(raw, event, metadata):
    """Emit evidence for event-specific losses in the filing's current reporting window."""
    if not STORM.fullmatch(event):
        return []
    doc = html.fromstring(raw)
    currency = report_currency(doc)
    result = []
    summary = None
    dated_heading = None
    summary_at = period_at = -100
    segment = False
    for i, node in enumerate(doc.xpath(base.BLOCKS)):
        if base.hidden(node) or any(base.hidden(n) for n in node.xpath(".//*[@hidden or @style or local-name()='ix:hidden']")):
            continue
        text = base.visible(node)
        if not text:
            continue
        if (len(text) < 120 and SEGMENT.search(text)
                and (text.endswith(":") or not text.endswith("."))):
            summary, dated_heading, segment = None, None, True
        caption = GROUP_TABLE.search(text)
        if caption and not SEGMENT.search(text):
            summary, summary_at, segment = base.proof(node, caption[0]), i, False
        if len(text) < 120 and (base.PERIOD.search(text) or base.QUARTER.search(text)) and not text.endswith("."):
            window = read_period(text, date.fromisoformat(metadata["report_date"]), metadata["form"])
            dated_heading = (window[0], base.proof(node, window[1][0])) if window else None
            period_at = i
        if event.casefold() not in text.casefold():
            continue
        previous_period = None
        for offset, clause in clauses(text):
            subject = GROUP.search(clause)
            # Company-level table footnotes rely on the current table introduction;
            # narrative in a segment section cannot establish group-wide scope.
            scope = base.span(node, text, offset + subject.start(), len(subject[0])) if subject else None
            if not scope and summary and i - summary_at <= 12:
                scope = summary
            if scope is not None and not segment:
                fact = assertion(node, text, offset, clause, event, metadata, scope, currency,
                                 previous_period or (dated_heading if i - period_at <= 6 else None))
                if fact:
                    result.append(fact)
            # Only carry a date from an adjacent, unambiguous issuer-level results statement.
            window = read_period(clause, date.fromisoformat(metadata["report_date"]), metadata["form"])
            if window and scope and not SEGMENT.search(clause) and not re.search(r"\b(?:compared|versus|prior)\b", clause, re.I):
                dated = window[1]
                previous_period = window[0], base.span(node, text, offset + dated.start(), len(dated[0]))
            else:
                previous_period = None
    return result
