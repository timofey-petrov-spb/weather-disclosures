"""Trace reported storm losses through grouped SEC table headings and event subtotals."""
from calendar import monthrange
from datetime import date
from decimal import Decimal
from pathlib import Path
import re
import sys

from lxml import html

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import locator as core


I = re.I
SCALE = re.compile(r"(?:\b(?:U\.?S\.?\s*)?dollars?|\bUSD|\$)\s+in\s+(thousands|millions|billions)\b", I)
YEAR_GROUP = re.compile(r"((?:19|20)\d{2})\s+(?:notable\s+)?loss(?:es and loss expenses| events)(?:\s*\(\d+\))?", I)
ANNUAL = re.compile(r"years? ended ([a-z]+) (\d{1,2}),?", I)
WINDOW = re.compile(r"\b(three months|six months|nine months|year|twelve months) ended "
                    r"([a-z]+) (\d{1,2}),?\s+(\d{4})\b", I)
QUARTER = re.compile(r"\b(?:for|during) the (first|second|third|fourth) quarter of (\d{4})\b", I)
TITLE = re.compile(r"\b(?:table|chart)\b", I)
SCOPE = re.compile(r"\b(?:our (?:financial|underwriting) results|the company incurred losses|consolidated)\b", I)
SUBGROUP = re.compile(r"\b(?:subsidiar(?:y|ies)|segments?|divisions?|territor(?:y|ies)|regions?|"
                      r"domestic|international|commercial lines|personal lines)\b", I)
LOCAL_RESULTS = re.compile(r"(?i:\b(?:results|operations|business|exposure|losses) (?:only |solely )?"
                           r"(?:in|from|within|across|for) (?:the )?)(?:[A-Z][a-z]+|U\.S\.)")
LOSS_HEADER = re.compile(r"(net )?loss(?:es)? (?:and|&) loss (?:(?:settlement|adjustment) )?expenses?"
                         r"(?:,? (net of reinsurance))?", I)
NET_CONTEXT = re.compile(r"\blosses and loss expenses,?\s+net of reinsurance\b", I)
OWNER_TOTAL = re.compile(r"(?:total|consolidated|company total)", I)
EVENT = re.compile(r"(?:Hurricane|Tropical Storm) [a-z]+", I)
METRIC = "reported_loss_and_loss_expenses"
SECTION_SEP = r"[\s:\-\u0096\u0097\u2013\u2014\ufffd]+"
LINE = r"(?:property|marine|specialty|casualty)"
ROUNDED_AMOUNT = r"\$([\d,]+(?:\.\d+)?)\s+(thousand|million|billion)"
ROUNDED_PAIR = re.compile(r"\b(Hurricane|Tropical Storm)s\s+([A-Za-z]+) and ([A-Za-z]+) of\s+"
                          + ROUNDED_AMOUNT + r"\s+and\s+" + ROUNDED_AMOUNT + r",\s+respectively\b", I)
NEIGHBOURS = ("preceding::*[self::table or ((self::p or self::div or self::caption or self::h3 or self::h4)"
              " and not(.//div or .//p or .//table) and not(ancestor::table))][position() <= 36]")


def local_introduction(table):
    """Stop at a prior table or substantive block; allow page numbers and a currency caption."""
    units = []
    for node in reversed(table.xpath(NEIGHBOURS)):
        text = core.visible(node)
        if node.tag == "table":
            break
        if not text or text.isdigit():
            continue
        if len(text) < 100 and SCALE.search(text):
            units.append((node, text))
            continue
        sentences = [x for x in re.split(r"(?<=[.!?])\s+", text) if TITLE.search(x)]
        if len(sentences) == 1:
            return (node, sentences[0]), units
        break
    return None, units


def period_start(end, months):
    index = end.year * 12 + end.month - months
    return date(index // 12, index % 12 + 1, 1)


def resolve_window(intro, top, group, meta):
    node, sentence = intro
    end = date.fromisoformat(meta["report_date"])
    if monthrange(end.year, end.month)[1] != end.day:
        return None
    periods = []
    evidence = {}
    if group:
        # A statement covering multiple years needs a governing year on this row group.
        header = next((h for row in top for h in row if ANNUAL.fullmatch(h.text)), None)
        m = ANNUAL.fullmatch(header.text) if header else None
        if (not m or core.MONTH.get(m[1].casefold()) != end.month or int(m[2]) != end.day
                or int(YEAR_GROUP.fullmatch(group.text)[1]) != end.year
                or meta["form"] != "10-K" or str(end.year) not in sentence):
            return None
        periods.append(12)
        evidence.update(period_header=core.proof(header.node), period_group=core.proof(group.node))
    else:
        for m in WINDOW.finditer(sentence):
            if (core.MONTH.get(m[2].casefold()), int(m[3]), int(m[4])) != (end.month, end.day, end.year):
                return None
            periods.append({"three months": 3, "six months": 6, "nine months": 9,
                            "year": 12, "twelve months": 12}[m[1].lower()])
        for m in QUARTER.finditer(sentence):
            quarter = ("first", "second", "third", "fourth").index(m[1].lower()) + 1
            if (int(m[2]), quarter * 3) != (end.year, end.month):
                return None
            periods.append(3)
        if not periods and meta["form"] == "10-K" and re.search(r"\bfor the year[.\s]*$", sentence, I):
            periods.append(12)
    if len(set(periods)) != 1 or (periods[0] == 12) != (meta["form"] == "10-K"):
        return None
    evidence["period"] = core.proof(node, sentence)
    return period_start(end, periods[0]), end, evidence


def scale_for(top, surrounding):
    rows = [(c.node, c.text) for row in top for c in row] + surrounding
    found = [(node, text, m) for node, text in rows for m in SCALE.finditer(text)]
    if not found or any(core.FOREIGN_UNIT.search(text) for _, text in rows):
        return None
    factors = {core.FACTORS[m[1].lower()] for _, _, m in found}
    if len(factors) != 1:
        return None
    node, _, match = found[0]
    return factors.pop(), {"unit": core.proof(node, match[0])}


def header_path(top, amount):
    parts, owner = [], None
    has_owner_groups = any(any(OWNER_TOTAL.fullmatch(c.text) for c in row) for row in top)
    for row in top:
        for c in row:
            if not c.covers(amount):
                continue
            if OWNER_TOTAL.fullmatch(c.text):
                owner = c
            elif not (SCALE.search(c.text) or ANNUAL.fullmatch(c.text)
                      or re.fullmatch(r"catastrophe losses", c.text, I)):
                parts.append(c)
    if not parts or (has_owner_groups and owner is None):
        return None
    label = " ".join(re.sub(r"\s*\(\d+\)\s*$", "", c.text) for c in parts)
    matched = LOSS_HEADER.fullmatch(label)
    if not matched:
        return None
    return parts, owner, bool(matched[1] or matched[2])


def rounded_scale(intro, event, amount):
    """For an unscaled table, require a unique scale consistent with an explicitly ordered prose estimate."""
    node, sentence = intro
    pair = ROUNDED_PAIR.search(sentence)
    if not pair or core.FOREIGN_UNIT.search(sentence):
        return None
    storms = [f"{pair[1]} {pair[i]}".casefold() for i in (2, 3)]
    if storms.count(event.casefold()) != 1:
        return None
    pos = 4 + 2 * storms.index(event.casefold())
    written = Decimal(pair[pos].replace(",", ""))
    factor = core.FACTORS[pair[pos + 1].lower() + "s"]
    midpoint = written * factor
    half_step = Decimal(10) ** written.as_tuple().exponent * factor / 2
    number = Decimal(amount.text.lstrip("$").strip().replace(",", ""))
    scales = [s for s in (1, *core.FACTORS.values()) if midpoint - half_step <= number * s < midpoint + half_step]
    if len(scales) == 1:
        return scales[0], {"unit": core.proof(node, pair[0])}
    return None


def unsigned_amounts(row):
    """Keep full positive monetary cells; an isolated accounting sign can occupy its own HTML cell."""
    for i, cell in enumerate(row[1:], 1):
        if not core.AMOUNT.fullmatch(cell.text) or cell.text.lstrip("$").strip().startswith("("):
            continue
        prior = i - 1
        if row[prior].text == "$" and prior:
            prior -= 1
        if row[prior].text in ("(", "-", "−") or (i + 1 < len(row) and row[i + 1].text in (")", "%")):
            continue
        yield cell


def stacked_candidates(table, event, meta):
    rows = core.grid(table)
    start = next((i for i, row in enumerate(rows)
                  if any(core.AMOUNT.fullmatch(c.text) for c in row) or
                  (len(row) == 1 and (EVENT.fullmatch(row[0].text) or YEAR_GROUP.fullmatch(row[0].text)))), None)
    if start is None or start == 0:
        return []
    top = rows[:start]
    intro, surrounding = local_introduction(table)
    if not intro:
        return []
    unit = scale_for(top, surrounding)
    explicit_unit = any(re.search(r"\b(?:in (?:thousands|millions|billions|dollars)|currency)\b", value, I)
                        or core.FOREIGN_UNIT.search(value)
                        for value in [c.text for row in top for c in row] + [v for _, v in surrounding])
    if not unit and explicit_unit:
        return []
    node, sentence = intro
    named_total = re.compile(r"(?:total|consolidated|company total)" + SECTION_SEP + re.escape(event), I)
    total_first_line = re.compile(named_total.pattern + r"\s+" + LINE, I)
    same_event_subgroup = re.compile(r"[\w ,.()&']+" + SECTION_SEP + re.escape(event), I)
    event_heading = total_heading = year_group = None
    direct_block = True
    result = []
    for row in rows[start:]:
        label = row[0]
        if label.start != 0:
            continue
        if YEAR_GROUP.fullmatch(label.text):
            event_heading = total_heading = None
            year_group = label
            direct_block = True
            continue
        amounts = list(unsigned_amounts(row))
        if not amounts:
            if len(row) > 1 and re.fullmatch(LINE, label.text, I):
                continue
            total_heading = None
            if EVENT.fullmatch(label.text):
                event_heading = label if label.text.casefold() == event.casefold() else None
                direct_block = False
            elif named_total.fullmatch(label.text) and event_heading:
                total_heading = label
            elif not same_event_subgroup.fullmatch(label.text):
                # No binding may cross an unknown business or storm section.
                event_heading = None
                direct_block = False
            continue
        direct = direct_block and label.text.casefold() == event.casefold()
        subtotal = total_heading is not None and label.text.casefold() == "all lines"
        if not direct and not subtotal:
            if (event_heading and total_first_line.fullmatch(label.text)
                    and (label.node.xpath(".//br") or any(named_total.fullmatch(core.visible(n))
                         for n in label.node.xpath(".//i | .//em | .//b | .//strong")))):
                total_heading = label
            elif total_heading and not re.fullmatch(LINE, label.text, I):
                total_heading = None
            continue
        for amount in amounts:
            path = header_path(top, amount)
            if not path:
                continue
            parts, owner, net = path
            implied_net = NET_CONTEXT.search(sentence)
            if (not net and not implied_net) or re.search(r"\bgross (?:of reinsurance|losses)\b", sentence, I):
                continue
            if owner:
                if not re.search(r"\b(?:for each segment|by segment|consolidated)\b", sentence, I):
                    continue
            elif not SCOPE.search(sentence) or SUBGROUP.search(sentence) or LOCAL_RESULTS.search(sentence):
                continue
            evidence = {"column": core.proof(parts[-1].node), "scope": core.proof(node, sentence)}
            evidence.update({f"column_part_{i+1}": core.proof(c.node) for i, c in enumerate(parts)})
            if owner:
                evidence["business_group"] = core.proof(owner.node)
            if implied_net and not net:
                evidence["basis"] = core.proof(node, implied_net[0])
            if subtotal:
                evidence.update(event_section=core.proof(event_heading.node),
                                total_section=core.proof(total_heading.node), line_scope=core.proof(label.node))
            else:
                evidence["event_row"] = core.proof(label.node)
            candidate = core.cell_record(event, "event", METRIC, "net", "consolidated", evidence,
                                         resolve_window(intro, top, year_group, meta), amount,
                                         unit or rounded_scale(intro, event, amount), False)
            if candidate:
                result.append(candidate)
        if subtotal:
            total_heading = None
    return result


def locate(raw, event, metadata):
    """Preserve frozen candidates and add traceable, consolidated loss-and-expense observations."""
    if not EVENT.fullmatch(event):
        return []
    document = html.fromstring(raw, parser=html.HTMLParser(encoding="utf-8"))
    results = []
    for table in document.xpath("//table[not(.//table)]"):
        results.extend(core.table_candidates(table, event))
        text = " ".join(table.itertext()).casefold()
        if event.split()[-1].casefold() in text and "expense" in text:
            results.extend(stacked_candidates(table, event, metadata))
    return results
