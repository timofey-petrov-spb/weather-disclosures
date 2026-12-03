"""Read loss amounts from a consolidated group with separate currency and ratio columns."""
from decimal import Decimal
from pathlib import Path
import re
import sys

from lxml import html

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import headings

core = headings.core
LOSS = r"loss(?:es)? and (?:LAE|loss adjustment expenses?)"
CURRENCY = re.compile(r"(?:US\$|\$|USD|U\.S\. dollars?)", re.I)
FOREIGN = re.compile(r"\b(?:CAD|AUD|NZD|HKD|EUR|GBP|JPY|Canadian|Australian|Singapore|Hong Kong)|[CA]\$|[£€¥]", re.I)
SCALE = re.compile(r"\bin (thousands|millions|billions)\b", re.I)
DASHES = {"—", "–", "-", "\x96", "\x97", "\ufffd"}


def prior_blocks(table):
    for node in table.itersiblings(preceding=True):
        if not isinstance(node.tag, str):
            continue
        if node.tag == "table" or node.xpath(".//table"):
            break
        text = core.visible(node)
        if text:
            yield node, text


def scale(text):
    matches = {m[1].lower() for m in SCALE.finditer(text)}
    if len(matches) == 1 and not FOREIGN.search(text):
        return core.FACTORS[matches.pop()]


def numeric(row, header):
    """Use only the number inside this heading's horizontal span; reject negative or ratio cells."""
    cells = [c for c in headings.unsigned_amounts(row) if header.covers(c)]
    return cells[0] if len(cells) == 1 else None


def number(cell):
    return Decimal(cell.text.lstrip("$").strip().replace(",", ""))


def period_evidence(table, meta):
    blocks = list(prior_blocks(table))
    if len(blocks) < 2:
        return None
    date_node, date_text = blocks[0]
    intro_node, intro = blocks[1]
    if (not headings.WINDOW.fullmatch(date_text) or not re.search(r"\btables?\b", intro, re.I)
            or not re.search(r"\b(?:for (?:each|all) (?:business )?(?:divisions?|segments?)|"
                             r"by (?:business )?(?:division|segment))\b", intro, re.I)
            or not re.search(LOSS, intro, re.I)
            or re.search(r"\b(?:gross|ceded|paid|premiums only|selected (?:divisions|segments)|"
                         r"(?:divisions|segments) (?:of|within) the (?!company\b|group\b))\b", intro, re.I)):
        return None
    period = headings.resolve_window((date_node, date_text), [], None, meta)
    factor = scale(intro)
    if period and factor:
        return period, factor, intro_node


def aligned_columns(headers):
    """Locate a currency and separate ratio column underneath each named business group."""
    groups = [row for row in headers if any(headings.OWNER_TOTAL.fullmatch(c.text) for c in row)]
    if len(groups) != 1 or len(groups[0]) < 2:
        return []
    totals = [c for c in groups[0] if headings.OWNER_TOTAL.fullmatch(c.text)]
    if len(totals) != 1:
        return []
    nested = [c for row in headers[headers.index(groups[0]) + 1:] for c in row]
    result = []
    for group in groups[0]:
        under = [c for c in nested if group.covers(c)]
        currencies = [c for c in under if CURRENCY.fullmatch(c.text)]
        ratios = [c for c in under if re.fullmatch(r"%\s*(?:of)?|percent(?:age)?(?: of)?", c.text, re.I)]
        if len(currencies) != 1 or len(ratios) != 1:
            return []
        money, ratio = currencies[0], ratios[0]
        if max(money.start, ratio.start) < min(money.stop, ratio.stop):
            return []
        result.append((group, money, ratio))
    return result


def segment_sum(row, columns, total):
    """Check that the reported consolidated amount agrees with the rounded divisional cells."""
    parts = []
    for group, header, _ in columns:
        if headings.OWNER_TOTAL.fullmatch(group.text):
            continue
        cell = numeric(row, header)
        if cell:
            parts.append(number(cell))
        elif any(header.covers(c) and c.text in DASHES for c in row):
            parts.append(Decimal(0))
        else:
            return False
    value = number(total)
    margins = [Decimal(10) ** v.as_tuple().exponent / 2 for v in [value, *parts] if v]
    return abs(sum(parts) - value) <= sum(margins)


def net_reconciliations(tables, period):
    """Read net reserve roll-forwards for the same reporting window and column year."""
    start, end, _ = period
    months = (end.year - start.year) * 12 + end.month - start.month + 1
    term = {3: "three months", 6: "six months", 9: "nine months", 12: "year"}[months]
    for table in tables:
        captions = list(prior_blocks(table))
        if not captions:
            continue
        caption, text = captions[0]
        factor = scale(text)
        if not factor or not re.search(r"activity in the liability for unpaid losses", text, re.I):
            continue
        local = [n for n in table.itersiblings(preceding=True) if isinstance(n.tag, str)][:18]
        notes = next((n for n in local if re.fullmatch(r"notes to (?:the )?consolidated financial statements.{0,55}",
                                                        core.visible(n), re.I)), None)
        if notes is None:
            continue
        rows = core.grid(table)
        def row_matching(pattern):
            matches = [i for i, r in enumerate(rows) if re.fullmatch(pattern, r[0].text, re.I)]
            return matches[0] if len(matches) == 1 else None
        first = row_matching(r"net unpaid " + LOSS + r", beginning of (?:year|period)")
        used = row_matching(r"total " + LOSS + r" incurred")
        last = row_matching(r"net unpaid " + LOSS + r", end of (?:year|period)")
        if None in (first, used, last) or not first < used < last:
            continue
        activity = rows[first + 1:used]
        if not any(re.fullmatch(r"add:\s*" + LOSS + r" incurred related to:", r[0].text, re.I) for r in activity):
            continue
        if any(re.search(r"\b(?:gross|ceded)\b", r[0].text, re.I) for r in activity):
            continue
        body = next((i for i, r in enumerate(rows) if re.search(r"(?:unpaid|incurred) losses", r[0].text, re.I)), first)
        headers = [c for row in rows[:body] for c in row]
        for year in [c for c in headers if c.text == str(end.year)]:
            if months == 12:
                date_pattern = rf"\byears? ended {end.strftime('%B')} {end.day},?\s+{end.year}\b"
                if not re.search(date_pattern, text, re.I):
                    continue
                window_proof = core.proof(caption)
            else:
                period_head = [c for c in headers if c.covers(year) and c.text.casefold() == term + " ended"]
                date_head = [c for c in headers if c.covers(year) and c.text.rstrip(",").lower()
                             == f"{end.strftime('%B').lower()} {end.day}"]
                if len(period_head) != 1 or len(date_head) != 1:
                    continue
                window_proof = core.proof(period_head[0].node)
            amount = numeric(rows[used], year)
            if not amount:
                continue
            has_currency = any(year.covers(c) and CURRENCY.fullmatch(c.text) for r in rows for c in r)
            if not has_currency:
                continue
            refs = {"basis_open": core.proof(rows[first][0].node), "basis_close": core.proof(rows[last][0].node),
                    "basis_incurred": core.proof(rows[used][0].node), "basis_amount": core.proof(amount.node),
                    "basis_year": core.proof(year.node), "basis_window": window_proof,
                    "basis_unit": core.proof(caption, SCALE.search(text)[0]), "consolidated_notes": core.proof(notes)}
            yield number(amount) * factor, refs


def locate(raw, event, metadata):
    """Return original positive loss cells; comparison of dated endpoints is handled separately."""
    if not headings.EVENT.fullmatch(event):
        return []
    doc = html.fromstring(raw, parser=html.HTMLParser(encoding="utf-8"))
    tables = doc.xpath("//table[not(.//table)]")
    event_tables, reserve_tables = [], []
    for table in tables:
        text = " ".join(table.itertext()).casefold()
        if event.casefold() in text and "total" in text:
            event_tables.append(table)
        if "unpaid losses" in text and "incurred" in text:
            reserve_tables.append(table)
    output = []
    for table in event_tables:
        context = period_evidence(table, metadata)
        if not context:
            continue
        period, factor, caption = context
        rows = core.grid(table)
        starts = [i for i, r in enumerate(rows) if re.fullmatch(r"total (?:net )?" + LOSS, r[0].text, re.I)]
        if len(starts) != 1:
            continue
        start = starts[0]
        columns = aligned_columns(rows[:start])
        if not columns:
            continue
        group, dollar, pct = next(c for c in columns if headings.OWNER_TOTAL.fullmatch(c[0].text))
        aggregate = numeric(rows[start], dollar)
        if not aggregate:
            continue
        if (re.search(r"\bnet\b", rows[start][0].text, re.I)
                and re.search(r"\bconsolidated\b", core.visible(caption), re.I)):
            basis = {"basis": core.proof(rows[start][0].node)}
        else:
            reference = number(aggregate)
            half_display_unit = Decimal(10) ** reference.as_tuple().exponent / 2
            net_totals = list(net_reconciliations(reserve_tables, period))
            if len({v for v, _ in net_totals}) != 1 or abs(reference - net_totals[0][0] / factor) >= half_display_unit:
                continue
            basis = net_totals[0][1]
        dated_section = None
        for row in rows[start + 1:]:
            label = row[0]
            if len(row) == 1:
                # Only a current-period event breakdown may supply a storm loss.
                year_heading = re.fullmatch(r"(\d{4}) events:?", label.text, re.I)
                if year_heading and int(year_heading[1]) == period[1].year:
                    dated_section = label
                elif re.fullmatch(r"(?:current(?:[- ](?:year|period))? events|catastrophe losses):?", label.text, re.I):
                    dated_section = label
                else:
                    dated_section = None
                continue
            if dated_section is None:
                continue
            if label.start != 0 or label.text.casefold() != event.casefold():
                continue
            value = numeric(row, dollar)
            if value is None or not segment_sum(row, columns, value):
                continue
            evidence = {"event_row": core.proof(label.node), "business_group": core.proof(group.node),
                        "column": core.proof(dollar.node), "percentage_header": core.proof(pct.node),
                        "aggregate": core.proof(aggregate.node), "measure": core.proof(rows[start][0].node),
                        "event_section": core.proof(dated_section.node), "scope": core.proof(caption), **basis}
            unit = (factor, {"unit": core.proof(caption, SCALE.search(core.visible(caption))[0])})
            result = core.cell_record(event, "event", headings.METRIC, "net", "consolidated",
                                      evidence, period, value, unit, False)
            if result:
                output.append(result)
    return output
