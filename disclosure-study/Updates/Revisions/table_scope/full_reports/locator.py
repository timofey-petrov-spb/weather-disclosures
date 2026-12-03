"""Locate reported hurricane losses in complete SEC HTML using table structure."""
from calendar import month_name, monthrange
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
import re

from lxml import html

import alias


FLAGS = re.I
ROWS = "./tr|./thead/tr|./tbody/tr|./tfoot/tr"
MONTH = {name.casefold(): i for i, name in enumerate(month_name) if name}
PERIOD = re.compile(r"(?:for the )?(three months|six months|nine months|year|twelve months) ended "
                    r"([a-z]+) (\d{1,2})(?:,?\s*(\d{4}))?,?", FLAGS)
YEAR = re.compile(r"(?:19|20)\d\d")
ANNUAL_SCOPE = re.compile(r"\b(?:losses(?: and loss expenses)? incurred|incurred catastrophe losses)"
                          r" for (?:the )?(?:past |last |previous )?(?:(?:two|three|four|five|\d+) )?calendar years?\b", FLAGS)
EXPENSE = re.compile(r"net claims? and claims? expenses? incurred", FLAGS)
CAT_LOSS = re.compile(r"(?:consolidated property casualty insurance )?catastrophe losses "
                      r"(?:and loss expenses )?incurred", FLAGS)
PC_SCOPE = re.compile(r"consolidated property casualty insurance(?: results)?", FLAGS)
REPORTED = re.compile(r"reported loss(?:es)? (?:&|and) (?:lae|loss adjustment expenses?)", FLAGS)
GROSS = re.compile(r"(?:P\s*&\s*C|property (?:and |& )?casualty) segment gross reported losses and "
                   r"(?:LAE|loss adjustment expenses) by catastrophe event", FLAGS)
NET = re.compile(r"net of reinsurance", FLAGS)
SCALE = re.compile(r"(?<![\w$])\(?\s*(?:(?:U\.?S\.?\s*)?dollars?|USD|\$)?\s*in (thousands|millions|billions)"
                   r"(?:,\s*net of reinsurance)?\s*\)?", FLAGS)
FOREIGN_UNIT = re.compile(r"(?:CAD|EUR|GBP|AUD|Canadian|Australian|Singapore|HKD|C\$|A\$|€|£)", FLAGS)
DIRECT_LOSS = re.compile(r"(gross|net)\s+(?:(?:insurance|catastrophe)\s+)?"
                         r"(?:(incurred|reported|ultimate|estimated)\s+)?loss(?:es)?"
                         r"(?:\s*[, ]*\s*(?:and|&|including)\s+(LAE|loss adjustment expenses?))?", FLAGS)
FACTORS = {"thousands": 1_000, "millions": 1_000_000, "billions": 1_000_000_000}
NUMBER = r"(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?"
AMOUNT = re.compile(rf"(?:\$\s*)?(?:{NUMBER}|\({NUMBER}\))")
REGION = r"(?:midwest|northeast|northwest|southeast|southwest|north|south|east|west|central|gulf coast)"


def visible(node):
    """Preserve inline number formatting, adding whitespace at explicit breaks."""
    def chunks(element):
        if element.text:
            yield element.text
        for child in element:
            if isinstance(child.tag, str):
                if child.tag.lower() == "br":
                    yield " "
                yield from chunks(child)
            if child.tail:
                yield child.tail
    return " ".join("".join(chunks(node)).split())


def proof(node, excerpt=None):
    return {"xpath": node.getroottree().getpath(node), "text": excerpt if excerpt is not None else visible(node)}


@dataclass
class Cell:
    node: object
    text: str
    start: int
    stop: int

    def covers(self, cell):
        return self.start <= cell.start and cell.stop <= self.stop


def grid(table):
    rows, occupied = [], {}
    for y, row in enumerate(table.xpath(ROWS)):
        cells, x = [], 0
        for node in row.xpath("./td|./th"):
            if "hidden" in node.attrib or "display:none" in node.get("style", "").replace(" ", "").lower():
                continue
            width, height = (node.get(attr, "1") for attr in ("colspan", "rowspan"))
            if not all(v.isdigit() and 0 < int(v) <= 300 for v in (width, height)):
                return []
            width, height = int(width), int(height)
            while any(occupied.get(i, 0) > y for i in range(x, x + width)):
                x += 1
            for i in range(x, x + width):
                occupied[i] = y + height
            text = visible(node)
            if text:
                cells.append(Cell(node, text, x, x + width))
            x += width
        if cells:
            rows.append(cells)
    return rows


def previous_blocks(table):
    """Collect neighbouring prose and the nearest enclosing business heading."""
    wrapper = table
    while wrapper.getprevious() is None and wrapper.getparent() is not None and wrapper.getparent().tag not in {"html", "body"}:
        wrapper = wrapper.getparent()
    near, scope, adjacent = [], None, True
    for i, node in enumerate(wrapper.itersiblings(preceding=True)):
        if i >= 60:
            break
        if not isinstance(node.tag, str):
            continue
        has_table = node.tag == "table" or node.find(".//table") is not None
        if has_table:
            adjacent = False
        else:
            value = visible(node)
            if not value:
                continue
            if i < 12 and adjacent:
                near.append((node, value))
            if len(value) < 120 and (PC_SCOPE.fullmatch(value) or
                    re.fullmatch(r".*(?:lines|segment|insurance) (?:insurance )?(?:results|operations)", value, FLAGS) or
                    re.fullmatch(r"(?:commercial lines|personal lines|life insurance|reinsurance)(?: segment)?", value, FLAGS)):
                scope = (node, value)
                break
    return near, scope


def find_phrase(blocks, pattern):
    for node, value in blocks:
        for sentence in re.split(r"(?<=[.!?])\s+", value):
            match = pattern.search(sentence)
            if match and not re.search(r"\b(?:not|except|excluding)\b", sentence[:match.start()], FLAGS):
                return proof(node, match.group())
    return None


def annual_description(blocks):
    for node, value in blocks:
        for sentence in re.split(r"(?<=[.!?])\s+", value):
            match = ANNUAL_SCOPE.search(sentence)
            if match and not re.search(r"\b(?:quarter|quarters|months|fiscal|not|except|excluding)\b", sentence, FLAGS):
                return proof(node, match.group())
    return None


def direct_anchor(text, event):
    target = event.casefold()
    name = re.sub(r"^(?:hurricane|tropical storm) ", "", target)
    if text.casefold() in {target, name}:
        return "event"
    match = re.fullmatch(rf"({REGION}(?:\s*,\s*{REGION})*)\s*\((?:hurricane |tropical storm )?{re.escape(name)}\)", text, FLAGS)
    return ", ".join(sorted(region.strip().casefold() for region in match[1].split(","))) if match else None


def resolve_period(headers, data, years, annual, event_column):
    candidates = []
    for row in headers:
        periods = [(c, PERIOD.fullmatch(c.text)) for c in row if PERIOD.fullmatch(c.text)]
        for cell, match in periods:
            if cell.covers(data) or (event_column in row and len(periods) == 1 and cell.start < data.start):
                candidates.append((cell, match))
    if candidates:
        if len({cell.text.casefold() for cell, _ in candidates}) != 1:
            return None
        cell, match = candidates[-1]
        year = int(match[4] or (years.text if years else 0))
        month = MONTH.get(match[2].casefold())
        if not 1900 <= year <= 2100 or not month or int(match[3]) != monthrange(year, month)[1]:
            return None
        months = {"three months": 3, "six months": 6, "nine months": 9, "twelve months": 12, "year": 12}[match[1].lower()]
        month_index = year * 12 + month - months
        evidence = {"period": proof(cell.node)}
        if not match[4]:
            evidence["year"] = proof(years.node)
        return (date(month_index // 12, month_index % 12 + 1, 1),
                date(year, month, int(match[3])), evidence)
    if years and annual and not any(PERIOD.fullmatch(c.text) for row in headers for c in row):
        y = int(years.text)
        return date(y, 1, 1), date(y, 12, 31), {"period": proof(years.node), "annual_definition": annual}
    return None


def unit_evidence(headers, row, amount):
    units = [(c, m) for h in headers for c in h if (m := SCALE.search(c.text))]
    if not units or len({m[0].lower() for c, m in units}) != 1:
        return None
    cell, match = units[0]
    if FOREIGN_UNIT.search(cell.text):
        return None
    evidence = {"unit": proof(cell.node, match[0])}
    if not re.search(r"dollars?|USD|\$", match[0], FLAGS):
        symbols = [c for c in row if c.text == "$" and c.stop == amount.start]
        if not symbols and not amount.text.startswith("$"):
            return None
        evidence["currency"] = proof(symbols[0].node if symbols else amount.node, "$")
    return FACTORS[match[1].lower()], evidence


def cell_record(event, footprint, role, basis, entity, evidence, period, amount, unit, expense):
    if not period or not unit:
        return None
    text = amount.text.lstrip("$").strip()
    if text.startswith("(") != expense:
        return None
    dollars = Decimal(text.strip("()").replace(",", "")) * unit[0]
    if dollars != dollars.to_integral_value():
        return None
    start, end, period_proof = period
    return {"event": event, "footprint": footprint, "measure": role, "basis": basis, "entity_scope": entity,
            "period_start": start.isoformat(), "period_end": end.isoformat(), "usd": int(dollars),
            "evidence": {**evidence, **period_proof, **unit[1], "amount": proof(amount.node)}}


def header_for_amount(headers, amount, pattern):
    for row in reversed(headers):
        for cell in row:
            if not cell.covers(amount):
                continue
            if pattern.fullmatch(cell.text):
                return cell
            if re.search(r"\b(?:total|premiums?|recoveries|count|loss(?:es)?|other|reserves?)\b", cell.text, FLAGS):
                return None
    return None


def table_candidates(table, event):
    raw_text = " ".join(table.itertext()).casefold()
    if not any(term in raw_text for term in ("lae", "total", "claims", "loss")):
        return []
    if not (event.split()[-1].casefold() in raw_text or re.search(r"\bcat(?:astrophe)?\s*(?:code\s*)?\d", raw_text)):
        return []
    rows = grid(table)
    near, section = previous_blocks(table)
    caption = next((proof(n, v) for n, v in near if CAT_LOSS.fullmatch(v)), None)
    con_scope = find_phrase(near, re.compile(r"consolidated property casualty insurance catastrophe losses", FLAGS))
    if not con_scope and section and PC_SCOPE.fullmatch(section[1]):
        con_scope = proof(section[0], section[1])
    introductions = [(node, text) for node, text in near if re.search(r"\b(?:the following table|table (?:below|shows|provides))\b", text, FLAGS)]
    consolidated = find_phrase(introductions, re.compile(r"consolidated financial statements", FLAGS))
    owner = find_phrase(introductions, re.compile(r"\bconsolidated (?:financial statements|"
                                                  r"property (?:and |& )?casualty insurance|catastrophe losses)\b", FLAGS))
    gross = find_phrase(introductions, GROSS)
    annual = annual_description(near)
    codes = alias.bindings(table, event) if gross else {}
    result, year = [], None
    for i, row in enumerate(rows):
        if len(row) == 1 and row[0].start == 0 and YEAR.fullmatch(row[0].text):
            year = row[0]
            continue
        # A previous numerical body row must never define the role or scale of a later column.
        headers = [h for h in rows[:i] if not any(AMOUNT.fullmatch(c.text) and not YEAR.fullmatch(c.text) for c in h)]
        anchors = []
        for c in row:
            area = direct_anchor(c.text, event)
            code = alias.row_code(c.text) if codes else None
            if area:
                anchors.append((c, area, None))
            elif code in codes:
                anchors.append((c, "event", codes[code]))
        for amount in (c for c in row if AMOUNT.fullmatch(c.text)):
            if anchors:
                for anchor, area, mapping in anchors:
                    if anchor.start >= amount.start:
                        continue
                    # Mirrored year groups each have their own event and amount columns.
                    bands = [c for h in headers for c in h if PERIOD.fullmatch(c.text)]
                    anchored = [b for b in bands if b.covers(anchor)]
                    if anchored and not any(b.covers(amount) for b in anchored):
                        continue
                    total = header_for_amount(headers, amount, re.compile("Total", FLAGS))
                    reported = header_for_amount(headers, amount, REPORTED)
                    direct = header_for_amount(headers, amount, DIRECT_LOSS)
                    unit = unit_evidence(headers, row, amount)
                    ev = {"event_row": proof(anchor.node)}
                    if mapping:
                        ev["event_definition"] = mapping
                    if total and caption and con_scope and unit and NET.search(unit[1]["unit"]["text"]):
                        role, basis, entity = "incurred_catastrophe_loss_and_expense", "net", "consolidated_property_casualty"
                        ev.update(column=proof(total.node), scope=con_scope, metric=caption)
                    elif reported and gross:
                        role, basis, entity = "reported_loss_and_adjustment_expenses", "gross", "property_casualty_segment"
                        ev.update(column=proof(reported.node), scope=gross)
                    elif direct and owner:
                        matched = DIRECT_LOSS.fullmatch(direct.text)
                        basis, timing, lae = matched.groups()
                        basis = basis.lower()
                        if basis == "gross" and unit and NET.search(unit[1]["unit"]["text"]):
                            continue
                        role = (timing or "unspecified").lower() + ("_loss_and_lae" if lae else "_loss")
                        entity = "consolidated_property_casualty" if "casualty" in owner["text"].lower() else "consolidated"
                        ev.update(column=proof(direct.node), scope=owner)
                    else:
                        continue
                    period = resolve_period(headers, amount, year, annual, None)
                    candidate = cell_record(event, area, role, basis, entity, ev, period, amount, unit, False)
                    if candidate:
                        result.append(candidate)
            elif consolidated:
                metric = next((c for c in row if EXPENSE.fullmatch(c.text)), None)
                if not metric:
                    continue
                head = next((c for h in reversed(headers) for c in h if c.covers(amount) and c.text.casefold() == event.casefold()), None)
                if head:
                    period = resolve_period(headers, amount, year, annual, head)
                    ev = {"column": proof(head.node), "scope": consolidated, "metric": proof(metric.node)}
                    candidate = cell_record(event, "event", "net_incurred_claims_expense", "net", "consolidated",
                                            ev, period, amount, unit_evidence(headers, row, amount), True)
                    if candidate:
                        result.append(candidate)
    return result


def locate(raw, event):
    """Find source-backed candidates. Pair selection is a separate step."""
    if not re.fullmatch(r"(?:Hurricane|Tropical Storm) [a-z]+", event, FLAGS):
        return []
    document = html.fromstring(raw, parser=html.HTMLParser(encoding="utf-8"))
    return [candidate for table in document.xpath("//table[not(.//table)]")
            for candidate in table_candidates(table, event)]
