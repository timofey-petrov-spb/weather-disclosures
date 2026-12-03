"""Read storm-attributed incurred insurance losses in dated, issuer-level narrative."""
from calendar import monthrange
from datetime import date
from decimal import Decimal
import re

from lxml import html


METRIC = "reported_loss_and_loss_expenses"
BLOCKS = "//p[not(ancestor::table or .//div or .//p or .//table)] | //div[not(ancestor::table or .//div or .//p or .//table)] | //li[not(ancestor::table or .//div or .//p or .//table)]"
CURRENCY_BLOCKS = "//p[not(.//div or .//p or .//table)]|//tr[not(.//table)]|//div[not(.//div or .//p or .//table)]"
HIDDEN = re.compile(r"display\s*:\s*none|visibility\s*:\s*hidden", re.I)
GROUP = re.compile(r"references(?: in this report)? to [^;]{0,105}?\b(?:we|our)\b.{0,70}?(?:mean|refer(?:s)? to)\s+.{1,95}?\bsubsidiaries\b|\bconsolidated financial statements include (?:the accounts of )?.{1,100}?and (?:its|our) (?:wholly.owned )?subsidiaries\b", re.I)
LOCAL_GROUP = re.compile(r"\b(?:on a consolidated basis|consolidated (?:net|gross) losses)\b", re.I)
US = r"(?:United States|U\.?S\.?) dollars?"
FOREIGN = re.compile(r"\b(?:Canadian|Australian|New Zealand|Hong Kong|Bermuda) dollars?\b|\b(?:CAD|AUD|HKD|NZD|GBP|EUR)\b|C\$|A\$|€|£", re.I)
REPORT_USD = re.compile(r"(?:all (?:currency |dollar )?amounts.{0,45}? in |(?:presented|stated|expressed) in (?:thousands of |millions of )?)" + US, re.I)
LOSS = re.compile(r"\bloss(?:es)?\s+and\s+(?:LAE|(?:loss\s+)?(?:(?:adjustment|settlement)\s+)?expenses?)\b", re.I)
BASIS = re.compile(r"\b(net|gross)\s+(?:catastrophe\s+|incurred\s+)?loss(?:es)?\b", re.I)
INCURRED = re.compile(r"\bincurred\b|\blosses?\b.{0,80}\bincluded\b", re.I)
OFF_SCOPE = re.compile(r"\b(?:segment|division|subsidiary|industry|insured industry|commercial lines|personal lines)\b|after[- ]tax|net of (?:tax|reinstatement premiums)", re.I)
OTHER_MEASURE = re.compile(r"\b(?:premiums?|recoverables?|recoveries|income|paid|cash|revenue|profit|prior.year development|reduction|increase in (?:reserves|losses)|per share)\b", re.I)
UNASSERTED = re.compile(r"\b(?:not|never|no longer|cannot|unable|unconfirmed|could|would|might|if|hypothetical|scenario|assuming|pro forma|whether|forecast|projected|modelled|modeled|instead of|rather than)\b|(?:didn|can)['’]t\b", re.I)
BEFORE_REINSURANCE = re.compile(r"\b(?:before|prior to|gross of|excluding) (?:ceded )?reinsurance\b", re.I)
AFTER_REINSURANCE = re.compile(r"\b(?:after|net of) (?:ceded )?reinsurance\b", re.I)
QUALIFIER = re.compile(r"\b(?:up to|at (?:least|most)|more than|less than|between|exceed(?:ed|ing)?|over|under)\s*$", re.I)
MONEY = r"(?P<money>(?P<symbol>(?:US\s*)?\$|USD\s+)\s*(?P<number>\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?)(?:\s*(?P<scale>billion|million|thousand))?)(?![\w%]|[.,]\d)"
SCALES = {None: 1, "billion": 10**9, "million": 10**6, "thousand": 10**3}
PERIOD = re.compile(r"\b(quarter|three months|six months|nine months|year|twelve months)\s+ended\s+([a-z]+)\s+(\d{1,2}),?\s+(\d{4})\b", re.I)
QUARTER = re.compile(r"\b(first|second|third|fourth) quarter (?:of |in )?(\d{4})\b", re.I)
MONTHS = dict(quarter=3, year=12, **{"three months": 3, "six months": 6, "nine months": 9, "twelve months": 12})
ORDER = ["first", "second", "third", "fourth"]
MONTH_NAMES = ("january february march april may june july august september october november december").split()
BOUNDARY = re.compile(r"(?<=[.!?])\s+(?=[A-Z(])")
POOLED = re.compile(r"^\s*(?:and|or|together with|combined with|as well as)\s+(?![$\(]|\busd\b|\ba\s+\$)\w|^\s*,\s*(?:Hurricane|Storm|Typhoon|Cyclone|and\b|[A-Z][a-z]+(?:,|\s+and\b))", re.I)


def visible(node):
    return " ".join(node.text_content().split())


def hidden(node):
    return any(n.get("hidden") is not None or HIDDEN.search(n.get("style", ""))
               or str(n.tag).lower() in {"ix:hidden", "ix:header"}
               for n in (node, *node.iterancestors()))


def proof(node, excerpt):
    text = visible(node)
    return span(node, text, text.index(excerpt), len(excerpt))


def span(node, text, start, length):
    return {"xpath": node.getroottree().getpath(node), "start": start, "end": start + length,
            "text": text[start:start + length]}


def sentence_ranges(text):
    start = 0
    for boundary in BOUNDARY.finditer(text):
        yield start, text[start:boundary.start()]
        start = boundary.end()
    yield start, text[start:]


def period_in(text, report_end):
    for match in PERIOD.finditer(text):
        months = MONTHS[match[1].casefold()]
        if match[2].casefold() not in MONTH_NAMES:
            continue
        month = MONTH_NAMES.index(match[2].casefold()) + 1
        if (int(match[4]), month, int(match[3])) != (report_end.year, report_end.month, report_end.day):
            continue
        if report_end.day != monthrange(report_end.year, month)[1]:
            continue
        index = report_end.year * 12 + month - months
        return date(index // 12, index % 12 + 1, 1), match
    for match in QUARTER.finditer(text):
        month = (1 + ORDER.index(match[1].casefold())) * 3
        if (int(match[2]), month, monthrange(int(match[2]), month)[1]) == (report_end.year, report_end.month, report_end.day):
            return date(report_end.year, month - 2, 1), match
    return None


def patterns(event):
    name = "(?P<event>" + re.escape(event) + r")\b"
    to_event = re.compile(MONEY + r"\s+(?:from|related to|attributable to|for|in respect of|with respect to|arising from|resulting from)\s+(?:the\s+)?" + name, re.I)
    from_event = re.compile(r"\b(?P<basis>net|gross)\s+(?:amount (?:recorded|incurred)|(?:incurred\s+)?loss(?:es)?(?: and (?:LAE|loss (?:adjustment )?expenses))?)\s+(?:for|from|related to|attributable to)\s+(?:the\s+)?" + name + r"\s+(?:was|were|(?:is|are) estimated (?:at|to be)|total(?:led|ed)?|of)\s+" + MONEY, re.I)
    return to_event, from_event


def local_fact(node, text, sentences, index, match, recent, group, usd, event, end):
    offset, sentence = sentences[index]
    previous = sentences[index - 1][1] if index else ""
    lead = sentence[:match.start()]
    if (OFF_SCOPE.search(sentence) or FOREIGN.search(sentence) or QUALIFIER.search(lead) or UNASSERTED.search(sentence)
            or OTHER_MEASURE.search(lead) or re.search(r"\b(?:respectively|excluding|except for)\b", sentence, re.I)
            or re.search(r"(?:\bto\s+|[-–(]\s*|\band\s+)\$?\s*$", lead, re.I)
            or POOLED.search(sentence[match.end():])
            or re.match(r"\s*(?:%|percent\b|per share\b|after[- ]tax|to \$|[-–]\s*\$|mn\b|bn\b|[mkb]\b)", sentence[match.end():], re.I)):
        return None
    if not match.groupdict().get("basis") and not re.search(r"\b(?:loss(?:es)?|events?)\b.{0,100}\b(?:included|incurred|of|were)\b", lead, re.I):
        return None
    # A standalone "amount recorded" sentence may inherit its loss heading and dated paragraph.
    window_start = sentences[index - 1][0] if index else offset
    local = text[window_start:offset + len(sentence)]
    if OFF_SCOPE.search(previous) or UNASSERTED.search(previous) or not INCURRED.search(local):
        return None
    metric = LOSS.search(local)
    metric_proof = span(node, text, window_start + metric.start(), len(metric[0])) if metric else None
    if not metric_proof and re.search(r"\bloss(?:es)? incurred\b", local, re.I):
        for other, label in reversed(recent[-4:]):
            metric = LOSS.search(label)
            if metric and not OFF_SCOPE.search(label):
                metric_proof = proof(other, metric[0])
                break
    if not metric_proof:
        return None
    if match.groupdict().get("basis"):
        basis = match["basis"]
        basis_proof = span(node, text, offset + match.start("basis"), len(basis))
    else:
        declarations = list(BASIS.finditer(local))
        if not declarations or len({m[1].lower() for m in declarations}) != 1:
            return None
        basis = declarations[-1][1]
        basis_proof = span(node, text, window_start + declarations[-1].start(), len(declarations[-1][0]))
    if ((basis.lower() == "net" and BEFORE_REINSURANCE.search(sentence)) or
            (basis.lower() == "gross" and AFTER_REINSURANCE.search(sentence))):
        return None
    # A date explicitly governing this claim must belong to this filing's period.
    if PERIOD.search(sentence) or QUARTER.search(sentence):
        governed = sentence[:match.start()] or sentence
    else:
        governed = previous
    if re.search(r"\b(?:versus|compared (?:to|with))\b", governed, re.I):
        return None
    reading = period_in(governed, end)
    if not reading:
        return None
    start, dated = reading
    unit = match["scale"].lower() if match["scale"] else None
    dollars = Decimal(match["number"].replace(",", "")) * SCALES[unit]
    if dollars != dollars.to_integral_value():
        return None
    money = match["money"].rstrip()
    if not usd and match["symbol"].strip().upper() == "$":
        return None
    period_offset = offset if governed != previous else window_start
    evidence = {"amount": span(node, text, offset + match.start("money"), len(money)),
                "unit": span(node, text, offset + match.start("money"), len(money)),
                "event": span(node, text, offset + match.start("event"), len(match["event"])),
                "basis": basis_proof, "measure": metric_proof, "scope": group,
                "period": span(node, text, period_offset + dated.start(), len(dated[0]))}
    if usd:
        evidence["reporting_currency"] = usd
    return {"event": event, "footprint": "event", "entity_scope": "consolidated", "measure": METRIC,
            "basis": basis.lower(), "period_start": start.isoformat(), "period_end": end.isoformat(), "usd": int(dollars),
            "source_kind": "narrative", "evidence": evidence}


def locate(raw, event, metadata):
    if not re.fullmatch(r"Hurricane [A-Za-z]+(?:[- ][A-Za-z]+)*", event, re.I):
        return []
    end = date.fromisoformat(metadata["report_date"])
    doc = html.fromstring(raw)
    usd = None
    for node in doc.xpath(CURRENCY_BLOCKS):
        value = visible(node)
        match = REPORT_USD.search(value)
        if match and not hidden(node):
            usd = proof(node, match[0])
            break
    to_event, from_event = patterns(event)
    results, recent = [], []
    group = None
    segment = False
    for node in doc.xpath(BLOCKS):
        if hidden(node) or any(hidden(el) for el in node.xpath(".//*[@hidden or @style or local-name()='ix:hidden']")):
            continue
        text = visible(node)
        if not text:
            continue
        declaration = GROUP.search(text)
        if declaration:
            group = proof(node, declaration[0])
            segment = False
        if len(text) < 110 and not text.endswith("."):
            if re.search(r"\b(?:segment|division)\b", text, re.I):
                segment = True
            elif re.match(r"(?:consolidated|results of operations)\b", text, re.I):
                segment = False
        local_scope = LOCAL_GROUP.search(text)
        filing_scope = proof(node, local_scope[0]) if local_scope else group
        if filing_scope and not segment and event.casefold() in text.casefold():
            sentences = list(sentence_ranges(text))
            for i, (_, clause) in enumerate(sentences):
                for pattern in (to_event, from_event):
                    for match in pattern.finditer(clause):
                        row = local_fact(node, text, sentences, i, match, recent, filing_scope, usd, event, end)
                        if row:
                            results.append(row)
        recent.append((node, text))
    return results
