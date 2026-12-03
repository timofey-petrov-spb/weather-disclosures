"""Locate a current, cumulative incurred-loss cell and retain its reinsurance terms."""
from datetime import date
from pathlib import Path
import re
import sys

from lxml import html

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import tables

core = tables.core
I = re.I
INCURRED = re.compile(r"\b(?:incurred\s+(?:(?:catastrophe|net|gross)\s+)*loss(?:es)?|"
                      r"loss(?:es)?(?: and (?:loss adjustment expenses?|LAE))?\s+incurred)\b", I)
DEVELOPMENT = re.compile(r"\bprior[- ]year reserve development\b", I)
WRONG_COLUMN = re.compile(r"\b(?:ultimate|paid|recoverables?|premiums?|ratios?|percent(?:age)?|"
                          r"revenues?|earnings|industry|ceded|gross|after[- ]tax|segment|division|"
                          r"excluding|except|incremental|allocated|not|forecast|hypothetical)\b|%", I)
RANGE = re.compile(r"\b(three months|six months|nine months|twelve months|year) ended "
                   r"([a-z]+) (\d{1,2})(?:,?\s+((?:19|20)\d{2}))?", I)
LENGTH = {"three months": 3, "six months": 6, "nine months": 9, "twelve months": 12, "year": 12}
NET = re.compile(r"\bnet of (?:reinsurance(?: recover(?:y|ies))?|recoveries under "
                 r"(?:all applicable |applicable )?reinsurance (?:policies|treaties))\b", I)
GROSS = re.compile(r"\b(?:gross(?: of reinsurance)?|before reinsurance|after[- ]tax)\b", I)
SCALE = re.compile(r"\b(?:in (thousands|millions|billions)|(thousands|millions|billions) of "
                   r"(?:U\.?S\.? |United States )?dollars)\b", I)
USD = re.compile(r"\b(?:USD|U\.?S\.? dollars?|United States dollars?)\b", I)
FOOT = re.compile(r"\((\d{1,2})\)\s*$")
BOUNDARY = re.compile(r"\b(?:except(?: for)?|exclud(?:ing|es)|other than)\s+", I)
OWNER = re.compile(r"\b(?:the company|our company|we recorded|our consolidated|"
                   r"our catastrophe losses|our losses|consolidated (?:losses|results))\b", I)
TABLE_INTRO = re.compile(r"\b(?:table|following|below)\b", I)
NO_SCOPE = re.compile(r"\b(?:industry|market[- ]wide|segment|subsidiary|division|"
                      r"illustrative|hypothetical|pro forma)\b", I)


def nearby(table, preceding):
    """Stop at a neighboring table, including a table inside a wrapper."""
    node = table
    while node.getparent() is not None and node.getparent().tag not in {"body", "html"}:
        if any(isinstance(s.tag, str) and (core.visible(s) or s.tag == "table" or s.xpath(".//table"))
               for s in node.itersiblings(preceding=preceding)):
            break
        node = node.getparent()
    out = []
    for sibling in node.itersiblings(preceding=preceding):
        if not isinstance(sibling.tag, str):
            continue
        if sibling.tag == "table" or sibling.xpath(".//table"):
            break
        if not tables.hidden(sibling):
            text = core.visible(sibling)
            if text:
                out.append((sibling, text))
        if len(out) >= 10:
            break
    return out


def consolidated_intro(table):
    intro = [(n, core.visible(n)) for n in table.xpath("./caption")] + nearby(table, True)
    for node, text in intro:
        sentence = re.split(r"(?<=[.!?])\s+", text, maxsplit=1)[0]
        if not TABLE_INTRO.search(sentence) and node.tag != "caption":
            continue
        if NO_SCOPE.search(sentence) or not OWNER.search(sentence) or not re.search(r"\bloss(?:es)?\b", sentence, I):
            return None
        if re.search(r"\b(?:limited|restricted) to\b|\btable (?:only |excludes? |covers? only )", text[len(sentence):], I):
            return None
        return node, sentence
    return None


def reporting_dollar(doc):
    """An unlabelled scale requires the reporting currency of the balance sheet."""
    assets = doc.xpath("//*[@name='us-gaap:Assets' or @name='ifrs-full:Assets']")
    refs = {n.get("unitref") for n in assets}
    if not assets or len(refs) != 1 or None in refs:
        return None
    ref = refs.pop()
    definitions = doc.xpath("//*[@id=$ref]", ref=ref)
    if len(definitions) != 1 or core.visible(definitions[0]).casefold() != "iso4217:usd":
        return None
    return {"currency": core.proof(definitions[0]), "reporting_assets": core.proof(assets[0])}


def terms(cell, explicit_basis, notes):
    """Keep the exact named exclusion in the comparison key on both dates."""
    value = cell.text
    if GROSS.search(value) or BOUNDARY.search(value):
        return None
    mode = NET.search(value) or NET.search(explicit_basis.text)
    if not mode:
        return None
    evidence = {"basis": core.proof(cell.node if NET.search(value) else explicit_basis.node, mode[0])}
    tax = "pre-tax" if re.search(r"\b(?:pre[- ]tax|before tax(?:es)?)\b", value + " " + explicit_basis.text, I) else "tax unspecified"
    suffix = tax
    mark = FOOT.search(value)
    if not mark:
        if any(BOUNDARY.search(t) and re.search(r"\b(?:treaty|treaties|reinsurance)\b", t, I)
               for _, t in notes if t.startswith("(")):
            return None
        return suffix, evidence
    matching = [(n, t) for n, t in notes if re.match(r"^\(\s*" + mark[1] + r"\s*\)", t)]
    if len(matching) != 1:
        return None
    node, note = matching[0]
    sentence = re.split(r"\.\s+(?=[A-Z])", note, maxsplit=1)[0].rstrip(".")
    if not NET.search(sentence) or GROSS.search(sentence) or re.search(r"\b(?:not|partly)\b", sentence, I):
        return None
    exclusions = list(BOUNDARY.finditer(sentence))
    if len(exclusions) > 1:
        return None
    if exclusions:
        tail = sentence[exclusions[0].end():]
        suffix_text = re.split(r",\s+the terms of which\b", tail, maxsplit=1, flags=I)[0].strip()
        if not re.fullmatch(r"[\w '’,-]+(?:treaty|treaties|agreement|program|cover|contract)s?", suffix_text, I):
            return None
        suffix_text = re.sub(r"^(?:(?:the )?company['’]s|our|the)\s+", "", suffix_text, flags=I)
        suffix += "; excluding " + suffix_text.casefold()
    elif re.search(r"\b(?:only|including|without|prior to|after|subject to|except|excluding)\b", sentence, I):
        return None
    evidence["reinsurance_note"] = core.proof(node, sentence)
    return suffix, evidence


def current_window(path, end, form):
    periods = [(c, m) for c in path for m in RANGE.finditer(c.text)]
    if len(periods) != 1 or form not in ("10-K", "10-Q"):
        return None
    cell, m = periods[0]
    months = LENGTH[m[1].casefold()]
    if months != end.month or (form == "10-K") != (months == 12):
        return None
    if core.MONTH.get(m[2].casefold()) != end.month or int(m[3]) != end.day:
        return None
    years = [c for c in path if core.YEAR.fullmatch(c.text)]
    if len(years) > 1 or (not years and not m[4]):
        return None
    if any(int(y) != end.year for y in [m[4], *(c.text for c in years)] if y):
        return None
    evidence = {"period": core.proof(cell.node, m[0])}
    if years:
        evidence["year"] = core.proof(years[0].node)
    return date(end.year, 1, 1), end, evidence


def candidates(table, event, meta, currency):
    intro = consolidated_intro(table)
    if not intro or tables.FOREIGN.search(intro[1]):
        return []
    end = date.fromisoformat(meta["report_date"])
    storm = re.escape(event)
    label_re = re.compile(rf"(?:\d+[A-Za-z]?\s*[-–—:]\s*)?{storm}(?:\s*\(((?:19|20)\d{{2}})\))?", I)
    rows = core.grid(table)
    # A numerical body row (or accident-year section) ends the header band.
    headers = []
    body_start = 0
    for i, row in enumerate(rows):
        if ((len(row) == 1 and row[0].start == 0 and core.YEAR.fullmatch(row[0].text))
                or label_re.fullmatch(row[0].text)
                or any(core.AMOUNT.fullmatch(c.text) and not core.YEAR.fullmatch(c.text) for c in row[1:])):
            body_start = i
            break
        headers.extend(row)
    if not headers:
        return []
    notes = nearby(table, False)
    out = []
    vintage_cell = None
    for row in rows[body_start:]:
        label = row[0]
        if len(row) == 1 and label.start == 0 and core.YEAR.fullmatch(label.text):
            vintage_cell = label
            continue
        match = label_re.fullmatch(label.text)
        if not match or label.start != 0:
            continue
        if any(tables.hidden(c.node) or any(tables.hidden(n) for n in c.node.xpath(".//*[@hidden or @style]")) for c in row):
            continue
        year = match[1] or (vintage_cell.text if vintage_cell is not None else None)
        if year and (year != str(end.year) or (match[1] and vintage_cell and match[1] != vintage_cell.text)):
            continue
        for amount in row[1:]:
            if not core.AMOUNT.fullmatch(amount.text):
                continue
            if any(c.stop == amount.start and c.text in {"(", "-", "−", "–"} or
                   c.start == amount.stop and c.text in {")", "%"} for c in row):
                continue
            path = [c for c in headers if c.covers(amount)]
            measures = [c for c in path if INCURRED.search(c.text)]
            if len(measures) != 1 or any(WRONG_COLUMN.search(c.text) for c in path):
                continue
            metric, = measures
            if any(not (c is metric or RANGE.search(c.text) or core.YEAR.fullmatch(c.text) or
                        SCALE.search(c.text) or re.fullmatch(r"[\s\x27’*$]+", c.text)) for c in path):
                continue
            if DEVELOPMENT.search(metric.text) and not year:
                continue
            # A combined header gives incurred amounts for current events and
            # reserve development for prior-year events. Only the former qualifies.
            if re.search(r"\bdevelopment\b", metric.text, I) and not DEVELOPMENT.search(metric.text):
                continue
            unit_cells = [c for c in headers if (c.covers(amount) or c.covers(label)) and SCALE.search(c.text)]
            if len(unit_cells) != 1:
                continue
            unit = unit_cells[0]
            if any(tables.FOREIGN.search(c.text) or tables.hidden(c.node) or any(tables.hidden(n)
                   for n in c.node.xpath(".//*[@hidden or @style]")) for c in [unit, *path]):
                continue
            if not USD.search(unit.text) and not currency:
                continue
            local_terms = terms(unit, metric, notes)
            window = current_window(path, end, meta["form"])
            if not local_terms or not window:
                continue
            suffix, evidence = local_terms
            name = "incurred losses and adjustment expenses" if re.search(r"\b(?:LAE|expenses?)\b", metric.text, I) else "incurred losses"
            evidence.update({"event_row": core.proof(label.node), "measure": core.proof(metric.node),
                             "scope": core.proof(*intro)})
            if vintage_cell:
                evidence["accident_year"] = core.proof(vintage_cell.node)
            scale = SCALE.search(unit.text)
            unit_proof = {"unit": core.proof(unit.node), **({} if USD.search(unit.text) else currency)}
            footprint = "event in " + year if year else "event"
            obs = core.cell_record(event, footprint, name + "; " + suffix,
                                   "net", "consolidated", evidence, window, amount,
                                   (core.FACTORS[(scale[1] or scale[2]).lower()], unit_proof), False)
            if obs:
                out.append(obs)
    return out


def locate(raw, event, source):
    if not tables.EVENT_NAME.fullmatch(event):
        return []
    doc = html.fromstring(raw, parser=html.HTMLParser(encoding="utf-8"))
    currency = reporting_dollar(doc)
    out = []
    for table in doc.xpath("//table[not(.//table)]"):
        if not tables.hidden(table) and event.casefold() in " ".join(table.itertext()).casefold():
            out.extend(candidates(table, event, source, currency))
    return out
