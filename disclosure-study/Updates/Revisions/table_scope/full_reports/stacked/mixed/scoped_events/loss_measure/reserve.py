"""Reconcile a named catastrophe in MD&A to consolidated, after-reinsurance incurred losses."""
from datetime import date
from decimal import Decimal
from pathlib import Path
import re
import sys
from urllib.parse import urlsplit

from lxml import html

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
sys.path.insert(0, str(HERE.parents[3]))
import locator
import narrative

NET = "us-gaap:PolicyholderBenefitsAndClaimsIncurredNet"
RESERVE = "us-gaap:LiabilityForUnpaidClaimsAndClaimsAdjustmentExpenseIncurredClaims1"
DIRECT = "us-gaap:PolicyholderBenefitsAndClaimsIncurredGross"
ASSUMED = "us-gaap:ReinsuranceEffectOnClaimsAndBenefitsIncurredAmountAssumed"
CEDED = "us-gaap:ReinsuranceEffectOnClaimsAndBenefitsIncurredAmountCeded"
CURRENT = "us-gaap:SupplementalInformationForPropertyCasualtyInsuranceUnderwritersCurrentYearClaimsAndClaimsAdjustmentExpense"
PRIOR = "us-gaap:SupplementalInformationForPropertyCasualtyInsuranceUnderwritersPriorYearClaimsAndClaimsAdjustmentExpense"
TAGS = {NET, RESERVE, DIRECT, ASSUMED, CEDED, CURRENT, PRIOR}
DIGITS = re.compile(locator.NUMBER)
LOSS_LABEL = re.compile(r"(net |total )?incurred losses and (?:LAE|loss adjustment expenses)", re.I)
CATASTROPHE = re.compile(r"\bcurrent[- ]year catastrophe losses (?:of|were|total(?:l)?ed)\s+" + narrative.MONEY, re.I)
UNSAFE = re.compile(r"\b(?:gross|before reinsurance|ceded|paid|recover(?:y|ies|able)|after.tax|industry|"
                    r"premium|hypothetical|if|forecast|expected|projected|would|could|segment)\b", re.I)


def located(node, match, offset=0):
    return narrative.span(node, locator.visible(node), offset + match.start(), len(match[0]))


def hidden_content(node):
    return narrative.hidden(node) or any(
        narrative.hidden(n) for n in node.xpath(".//*[@hidden or @style or name()='ix:hidden']")
    )


def money(match):
    """Displayed amount and its last reporting increment, in USD."""
    decimal = Decimal(match["number"].replace(",", ""))
    scale = narrative.SCALES[(match["scale"] or "").lower() or None]
    return decimal * scale, Decimal(10) ** decimal.as_tuple().exponent * scale


def matches_rounding(display, exact):
    amount, increment = display
    return abs(amount - exact) < increment / 2 or amount == exact


def contexts(doc, metadata):
    end = date.fromisoformat(metadata["report_date"])
    start = end.replace(month=1, day=1)
    cik = re.search(r"/data/(\d+)/", urlsplit(metadata.get("url", "")).path)
    if not cik:
        return {}, {}
    matching = {}
    for node in doc.xpath("//*[name()='xbrli:context']"):
        ids = node.xpath(".//*[name()='xbrli:identifier']")
        starts = node.xpath(".//*[name()='xbrli:startdate']/text()")
        ends = node.xpath(".//*[name()='xbrli:enddate']/text()")
        members = node.xpath(".//*[name()='xbrli:segment' or name()='xbrli:scenario']")
        if (len(ids) == 1 and locator.visible(ids[0]).lstrip("0") == cik[1].lstrip("0") and not members
                and starts == [start.isoformat()] and ends == [end.isoformat()]):
            matching[node.get("id")] = ids[0]
    usd = {n.get("id"): n for n in doc.xpath("//*[name()='xbrli:unit']")
           if [locator.visible(x) for x in n] == ["iso4217:USD"]}
    return matching, usd


def numeric_fact(tag):
    text = locator.visible(tag).replace(",", "")
    scale = tag.get("scale", "0")
    if (not DIGITS.fullmatch(locator.visible(tag)) or not re.fullmatch(r"-?\d{1,2}", scale)
            or tag.get("sign") not in (None, "-")
            or tag.get("format", "").split(":")[-1].lower() not in ("numdotdecimal", "num-dot-decimal", "")):
        return None
    return Decimal(text) * Decimal(10) ** int(scale) * (-1 if tag.get("sign") else 1)


def note_evidence(doc, metadata):
    contexts_by_id, usd = contexts(doc, metadata)
    if not contexts_by_id or not usd:
        return None
    tables = {}
    for tag in doc.xpath("//*[name()='ix:nonfraction']"):
        name = tag.get("name")
        if (name not in TAGS or tag.get("contextref") not in contexts_by_id
                or tag.get("unitref") not in usd or narrative.hidden(tag)):
            continue
        row = next(tag.iterancestors("tr"), None)
        if row is None:
            continue
        table = next(row.iterancestors("table"))
        cells = row.xpath("./td|./th")
        if not cells:
            continue
        tables.setdefault(table, {}).setdefault(name, []).append((tag, locator.visible(cells[0]), numeric_fact(tag)))

    statements, notes = [], []
    for table, facts in tables.items():
        # Competing values for a single consolidated concept in the same period are ambiguous.
        if any(len({v for _, _, v in rows}) != 1 or any(v is None for _, _, v in rows)
               for rows in facts.values()):
            return None
        facts = {key: items[0] for key, items in facts.items()}
        if NET in facts:
            n, label, value = facts[NET]
            if re.search(r"\bgross\b",label,re.I) and re.search(r"\bincurred\b",label,re.I):
                return None
            if LOSS_LABEL.fullmatch(label) and not label.lower().startswith("net "):
                headings = table.xpath("preceding::*[(self::p or self::div or self::h2 or self::h3 or self::caption) "
                                       "and not(ancestor::table or .//div or .//p or .//table) "
                                       "and string-length(normalize-space())>7][position()<=4]")
                titles = [h for h in headings if not narrative.hidden(h) and re.fullmatch(
                    r"(?:condensed )?consolidated statements? of (?:operations|(?:comprehensive )?income)"
                    r"(?: and comprehensive (?:income|loss)(?: \(loss\))?)?",locator.visible(h),re.I)]
                if titles:
                    statements.append((n,value,titles[-1]))
            if label.lower().startswith("net incurred") and LOSS_LABEL.fullmatch(label):
                if not {DIRECT, ASSUMED, CEDED} <= facts.keys():
                    continue
                parts = [facts[k] for k in (DIRECT, ASSUMED, CEDED)]
                if [p[1].lower() for p in parts] != ["direct", "assumed", "ceded"]:
                    return None
                if parts[0][2] + parts[1][2] - parts[2][2] != value:
                    return None
                notes.append((value, {"basis": locator.proof(n.xpath("ancestor::tr[1]")[0].xpath("./td|./th")[0]),
                                      "net_note_total": locator.proof(n),
                                      "ceded_display":locator.proof(parts[2][0].xpath("ancestor::td[1] | ancestor::th[1]")[-1]),
                                      **{f"note_{k}": locator.proof(p[0]) for k,p in zip(("direct","assumed","ceded"),parts)}}))
        if RESERVE in facts:
            n, label, value = facts[RESERVE]
            if not LOSS_LABEL.fullmatch(label) or not {CURRENT, PRIOR} <= facts.keys():
                continue
            if not re.fullmatch(r"current year",facts[CURRENT][1],re.I) or not re.fullmatch(r"prior years?",facts[PRIOR][1],re.I):
                return None
            if facts[CURRENT][2] + facts[PRIOR][2] != value:
                return None
            labels = [(locator.visible(r.xpath("./td|./th")[0]), r.xpath("./td|./th")[0])
                      for r in table.xpath(locator.ROWS) if r.xpath("./td|./th")]
            opening = [cell for text, cell in labels if re.search(r"^net reserves? (?:at )?(?:beginning|start)",text,re.I)]
            closing = [cell for text, cell in labels if re.search(r"^net reserves? (?:at )?(?:end|close)",text,re.I)]
            reinsurance = [cell for text, cell in labels if re.search(r"less reinsurance recoverables",text,re.I)]
            if len(opening) == len(closing) == len(reinsurance) == 1:
                notes.append((value, {"basis":locator.proof(opening[0]), "reinsurance":locator.proof(reinsurance[0]),
                                      "ending_net_reserves":locator.proof(closing[0]), "net_note_total":locator.proof(n),
                                      "prior_display":locator.proof(facts[PRIOR][0].xpath("ancestor::td[1] | ancestor::th[1]")[-1]),
                                      "note_current":locator.proof(facts[CURRENT][0]),"note_prior":locator.proof(facts[PRIOR][0])}))
    if not statements or not notes or len({v for _, v, _ in statements} | {v for v, _ in notes}) != 1:
        return None
    statement, total, title = statements[0]
    # Prefer the explicit direct + assumed - ceded bridge when available.
    _, proof = max(notes, key=lambda pair: "note_ceded" in pair[1])
    return total, {**proof, "consolidated_incurred":locator.proof(statement),"statement_heading":locator.proof(title),
                   "scope":locator.proof(contexts_by_id[statement.get("contextref")]),
                   "reporting_currency":locator.proof(usd[statement.get("unitref")])}


def dated(text, end):
    exact = narrative.period_in(text, end)
    if exact:
        return exact[0] == date(end.year,1,1)
    return end.month == 12 and end.day == 31 and bool(re.search(r"\bin\s+" + str(end.year) + r"\b",text,re.I))


def operating_scope(table):
    """Stay in the same operating discussion and require both a group and an incurred-loss heading."""
    nodes = table.xpath("preceding::*[(self::p or self::div or self::h2 or self::h3 or self::h4) "
                        "and not(ancestor::table or .//div or .//p or .//table) "
                        "and string-length(normalize-space())>5][position()<=30]")
    measure = None
    for node in reversed(nodes):
        text = locator.visible(node)
        if narrative.hidden(node):
            continue
        if (len(text) < 120 and re.search(r"\b(?:segment|division|subsidiary)\b", text, re.I)):
            break
        if measure is None and re.search(r"\b(?:our|consolidated) incurred losses and (?:LAE|loss adjustment expenses)",text,re.I):
            measure = node
        if measure is not None and re.search(r"\b(?:consolidated (?:net income|results of operations|underwriting results)"
                                             r"|group.wide operating results)\b",text,re.I):
            return {"operating_scope":locator.proof(node),"operating_measure":locator.proof(measure)}
    return None


def operating_bridge(table, end, cat_display, net):
    """Bind the current catastrophe subtotal and year-to-date incurred total to actual headers."""
    rows = locator.grid(table)
    current = [i for i, row in enumerate(rows) if len(row) == 1 and row[0].text == str(end.year)]
    if len(current) != 1:
        return None
    idx = current[0]
    header = [cell for row in rows[:idx] for cell in row]
    units = [c for c in header if re.fullmatch(r"\(?\s*(?:dollars?|USD)\s+in\s+(?:thousands|millions|billions)\s*\)?", c.text,re.I)]
    if len(units) != 1:
        return None
    scale = locator.FACTORS[re.search(r"thousands|millions|billions",units[0].text,re.I)[0].lower()]
    period_header = [c for c in header if re.fullmatch(
        r"(?:nine months|six months|three months|years?|twelve months)\s+ended\s+\w+\s+\d{1,2},?",c.text,re.I)]
    if len(period_header) != 1:
        return None
    period_text = re.sub(r"^years\b","year",period_header[0].text,flags=re.I).rstrip(",")
    if not dated(period_text + ", " + str(end.year),end):
        return None
    section = []
    for row in rows[idx+1:]:
        if len(row) == 1:
            break
        section.append(row)
    scope = operating_scope(table)
    if not scope:
        return None
    result = {**scope,"table_unit":locator.proof(units[0].node),"table_period":locator.proof(period_header[0].node),
              "table_year":locator.proof(rows[idx][0].node)}
    for key, row_label, needed_headers in (("current_catastrophes",r"catastroph(?:e|es)(?: losses)?",("current","year")),
                                           ("operating_total",r"total(?: segment)?",("total","incurred"))):
        found = [row for row in section if re.fullmatch(row_label,row[0].text,re.I)]
        if len(found) != 1:
            return None
        choices = []
        for c in found[0][1:]:
            if not DIGITS.fullmatch(c.text) or hidden_content(c.node):
                continue
            chain = [h for h in header if h.covers(c) and not hidden_content(h.node)]
            if all(word in {h.text.lower() for h in chain} for word in needed_headers):
                choices.append((c,chain))
        if len(choices) != 1:
            return None
        cell, chain = choices[0]
        x = Decimal(cell.text.replace(",",""))
        valid = (matches_rounding(cat_display,x*scale) if key == "current_catastrophes" else
                 matches_rounding((x*scale,Decimal(10)**x.as_tuple().exponent*scale), net))
        if not valid:
            return None
        result[key] = locator.proof(cell.node)
        result[key+"_label"] = locator.proof(found[0][0].node)
        for word in needed_headers:
            result[key+"_"+word] = locator.proof(next(h.node for h in chain if h.text.lower()==word))
    return result


def locate(raw, event, source):
    """Return a net observation only when independent reported totals reconcile."""
    if not re.fullmatch(r"(?:hurricane|tropical storm|cyclone|typhoon)\s+[a-z-]+",event,re.I):
        return []
    doc = html.fromstring(raw, parser=html.HTMLParser(encoding="utf-8"))
    data = note_evidence(doc,source)
    if data is None:
        return []
    total, note = data
    end = date.fromisoformat(source["report_date"])
    storm = re.compile(r"(?<![\w-])(?P<event>"+re.escape(event)+r")\s*\(\s*"+narrative.MONEY+r"\s*\)",re.I)
    observations = []
    for p in doc.xpath(narrative.BLOCKS):
        text = locator.visible(p)
        if event.lower() not in text.lower() or hidden_content(p):
            continue
        for offset, sentence in narrative.sentence_ranges(text):
            named = list(storm.finditer(sentence))
            cat = CATASTROPHE.search(sentence)
            if not cat or len(named) != 1 or named[0].start() < cat.end():
                continue
            introduction = sentence[cat.end():named[0].start()]
            conjunction = re.search(r"\b(?:and|or|together with)\s+(?:the\s+)?$",introduction,re.I)
            if (not dated(introduction,end) or UNSAFE.search(sentence)
                    or narrative.FOREIGN.search(sentence) or narrative.UNASSERTED.search(sentence)
                    or (conjunction and not introduction[:conjunction.start()].rstrip(" ,").endswith(")"))):
                continue
            table = p.xpath("preceding::table[not(.//table)][1]")
            if not table:
                continue
            cat_display = money(cat)
            bridge = operating_bridge(table[0],end,cat_display,total)
            if not bridge:
                continue
            amount = named[0]
            usd, _ = money(amount)
            subtotal = Decimal(bridge["current_catastrophes"]["text"].replace(",","")) * locator.FACTORS[
                re.search(r"thousands|millions|billions",bridge["table_unit"]["text"],re.I)[0].lower()]
            if usd > subtotal or usd != usd.to_integral_value():
                continue
            ev = {**note, **bridge, "amount": narrative.span(p,text,offset+amount.start("money"),len(amount["money"])),
                  "event":narrative.span(p,text,offset+amount.start("event"),len(amount["event"])),
                  "measure":located(p,cat,offset), "period":locator.proof(
                      p,sentence[cat.end():amount.start()].strip()), "unit":locator.proof(p,amount["money"])}
            observations.append({"event":event,"footprint":"event","entity_scope":"consolidated",
                                 "measure":narrative.METRIC,"basis":"net","period_start":end.replace(month=1,day=1).isoformat(),
                                 "period_end":source["report_date"],"usd":int(usd),
                                 "source_kind":"reconciled_incurred_prose","evidence":ev})
    return observations
