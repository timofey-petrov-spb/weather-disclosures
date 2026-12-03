"""Read dated loss columns within the same event group and accounting scope."""
from datetime import date
from pathlib import Path
import re
import sys

from lxml import html

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import headings

core = headings.core
I = re.I
EVENT_COL = re.compile(r"(?:catastrophe(?: event)?|storm|named storm|event)(?: name| description)?", I)
DATE_COL = re.compile(r"(?:event|storm|occurrence) date|date of (?:event|occurrence)", I)
PERIOD_COL = re.compile(r"(?:reporting )?period(?: ended)?", I)
EVENT_NAME = re.compile(r"(?:Hurricane|Tropical Storm) [A-Za-z]+(?:[- ][A-Za-z]+)*", I)
LOSS = re.compile(r"\b(?:incurred |reported |catastrophe |estimated |insurance )*loss(?:es)?\b"
                  r"(?:\s*(?:and|&|including)\s*(?:loss\s+)?(?:(?:adjustment|settlement)\s+)?(?:expenses?|LAE))?", I)
UNSAFE = re.compile(r"\b(?:ratio|percent(?:age)?|ceded|paid|recoverables?|premiums?|industry|"
                    r"after[- ]tax|tax benefit|earnings|per share|sublimit)\b|%", I)
SUBGROUP = re.compile(r"\b(?:segment|division|subsidiary|domestic|international|commercial lines|personal lines)\b", I)
GROUP = re.compile(r"\b(?:company(?:['’]s)?|consolidated|our(?:\s+(?:estimated|net|gross))?\s+"
                   r"(?:losses|catastrophe)|we (?:incurred|established|recorded|estimated|recognized|reported))\b", I)
TABLE_INTRO = re.compile(r"\b(?:following|below|table|summari[sz]e[ds]?)\b", I)
REPORT_YEAR = re.compile(r"\bduring (?:the year ended [a-z]+ \d{1,2},? )?((?:19|20)\d{2})\b", I)
REVERSE_UNIT = re.compile(r"\b(thousands|millions|billions) of (?:U\.?S\.?|United States) dollars?\b", I)
BARE_UNIT = re.compile(r"\bin (thousands|millions|billions)\b", I)
USD_UNIT = re.compile(r"(?:\b(?:U\.?S\.?\s*dollars?|USD|dollars?)|US\$|\$)\s*(?:in\s+)?"
                      r"(thousands|millions|billions)\b", I)
FOREIGN = re.compile(r"\b(?:CAD|AUD|NZD|HKD|EUR|GBP|JPY|Canadian dollars?|Australian dollars?|"
                     r"Singapore dollars?|Bermuda dollars?)\b|[CA]\$|[£€¥]", I)
CURRENCY_POLICY = re.compile(r"\b(?:all (?:dollar|currency) amounts|(?:the )?(?:company['’]s |consolidated )?"
                             r"financial statements|reporting currency)\s+(?:in (?:this|the) report\s+)?"
                             r"(?:(?:are|is)\s+)?(?:(?:expressed|reported|presented|stated) in\s+)?"
                             r"(?:in\s+)?(?:U\.?S\.?|United States) dollars?\b", I)
CONTRACT = re.compile(r"\b(?:through|under|pursuant to)\s+(?:(?:the|our|its|a|an)\s+)?"
                      r"([A-Z][\w&'-]*(?:\s+[A-Z][\w&'-]*){0,6}\s+(?:Agreement|Treaty|Contract|Cover))\b")
CARVE = re.compile(r"\(\s*(?:separate (?:to|from)|excluding)\s+(?:the\s+)?"
                  r"(?:\$[\d,.]+\s*(?:million|billion|thousand)?\s+)?([\w -]+?)\s+recover(?:y|ies)\s*\)", I)
STORM_IN_NOTE = re.compile(r"\b(?:Hurricanes?|Tropical Storms?|Typhoons?)\s+([A-Z][A-Za-z-]+)")
NET = re.compile(r"\bnet of (?:all |applicable )?(?:ceded )?(?:reinsurance|retrocession)(?: recoveries)?\b", I)
GROSS = re.compile(r"\b(?:gross (?:of |before )?(?:reinsurance|retrocession)|"
                   r"before (?:any )?(?:reinsurance|retrocession)(?: recoveries)?)\b", I)


def hidden(node):
    return any(el.get("hidden") is not None or
               re.search(r"display\s*:\s*none|visibility\s*:\s*hidden", el.get("style", ""), I)
               for el in (node, *node.iterancestors()))


def context(table):
    close, scope = core.previous_blocks(table)
    caption = [(n, core.visible(n)) for n in table.xpath("./caption")]
    return caption + close, scope


def issuer_context(blocks, scope, end):
    if scope and SUBGROUP.search(scope[1]):
        return None
    for node, text in blocks:
        if hidden(node):
            continue
        if not ((TABLE_INTRO.search(text) or node.tag == "caption") and GROUP.search(text)):
            continue
        if re.search(r"\b(?:industry(?:[- ]wide)? (?:loss(?:es)?|estimates?)|market[- ]wide|hypothetical|illustrative|"
                     r"pro forma|did not incur|did not establish|for example)\b", text, I):
            return None
        if SUBGROUP.search(text) and not re.search(r"\bconsolidated\b", text, I):
            return None
        year = REPORT_YEAR.search(text[:165])
        if year and int(year[1]) != end.year:
            continue
        return node, text
    return None


def basis_for(header, intro, event):
    """Preserve named contracts and carve-outs as part of the comparable subject."""
    text = header.text
    if UNSAFE.search(text) or not LOSS.search(text):
        return None
    if re.search(r"\b(?:exclud\w*|without|before|after)\b", text, I):
        return None
    name = "reported_loss_and_loss_expenses" if re.search(r"\b(?:expenses?|LAE)\b", text, I) else "reported_catastrophe_loss"
    node, note = intro
    # Capture the statement that actually defines the basis for this table.
    # A discussion of a recovery elsewhere in the paragraph is insufficient.
    defined = re.search(r"\b(?:the )?(?:losses|amounts|figures)(?: (?:shown|presented|reported|below|in the table))?"
                        r"\s+(?:are|were)\s+(?:presented\s+)?(net of\b|gross of\b|before\b)[^.;]*(?:\.\d[^.;]*)*", note, I)
    if defined:
        note_basis = defined[0]
        if re.search(r"\b(?:not|except for|partly|rather than|instead of|prior to)\b", note_basis, I):
            return None
        direction = "net" if defined[1].casefold() == "net of" else "gross"
        header_basis = re.search(r"\b(net|gross)\b", text, I)
        if header_basis and header_basis[1].lower() != direction:
            return None
        agreement = CONTRACT.search(note_basis)
        if agreement:
            named = STORM_IN_NOTE.findall(note_basis)
            if (not named or {s.casefold() for s in named} != {event.split(" ", 1)[-1].casefold()}
                    or re.search(r"\b(?:and|or)\s+(?:Hurricane\s+)?[A-Z][a-z]+", note_basis)
                    or len(list(CONTRACT.finditer(note_basis))) != 1):
                return None
            if direction != "net" or not re.search(r"\brecover(?:y|ies)\b", note_basis, I):
                return None
            carve = CARVE.search(note_basis)
            if "(" in note_basis and not carve:
                return None
            # A second covenant or further reductions would change comparability.
            if re.search(r"\b(?:and|plus|including|except|excluding|after)\b", CARVE.sub("", note_basis), I):
                return None
            terms = agreement[1].casefold()
            if carve:
                terms += "; excluding " + carve[1].strip().casefold()
            return direction, name + " net of " + terms, core.proof(node, note_basis)
        simple = NET if direction == "net" else GROSS
        if not simple.search(note_basis) or re.search(r"\b(?:and|but|except|excluding|tax)\b", note_basis, I):
            return None
        return direction, name, core.proof(node, note_basis)
    # Equivalently a caption can directly qualify the loss noun.
    general = re.search(r"\b(?:our|the company['’]s|consolidated)\s+(?:(?:catastrophe|incurred)\s+)*"
                        r"loss(?:es)?(?: and (?:LAE|loss adjustment expenses))?,?\s+"
                        r"(net of (?:all |ceded )?(?:reinsurance|retrocession)(?: recoveries)?|"
                        r"gross of (?:reinsurance|retrocession))\b", note, I)
    if general and not re.search(r"\b(?:except|excluding|including|tax|premium|agreement|treaty|contract)\b", note, I):
        mode = "net" if general[1].lower().startswith("net") else "gross"
        header_basis = re.search(r"\b(net|gross)\b", text, I)
        if not header_basis or header_basis[1].lower() == mode:
            return mode, name, core.proof(node, general[0])
        return None
    # Reject an unparsed local basis qualifier instead of silently assigning a broad basis.
    if re.search(r"\b(?:net of|gross of|recovery|recoveries|retrocession|reinstatement)\b", note, I):
        return None
    directions = set(re.findall(r"\b(net|gross)\b", text.casefold()))
    if len(directions) != 1:
        return None
    return directions.pop(), name, core.proof(header.node)


def monetary_unit(headers, node_text, policy):
    units = [(c.node, c.text) for c in headers] + [node_text]
    found = [(node, m) for node, text in units for pat in (USD_UNIT, REVERSE_UNIT) for m in pat.finditer(text)]
    if not found and policy is not None:
        found = [(node, m) for node, text in units for m in BARE_UNIT.finditer(text)]
    if not found or any(FOREIGN.search(text) for _, text in units):
        return None
    if len({m[1].casefold() for _, m in found}) != 1:
        return None
    node, match = found[0]
    evidence = {"unit": core.proof(node, match[0])}
    if not re.search(r"\bU\.?S\.?|USD|United States", match[0], I):
        if policy is None:
            return None
        evidence["reporting_currency"] = policy
    return core.FACTORS[match[1].lower()], evidence


def period_for(headers, row, amount, meta, intro):
    def window(node, title):
        if not headings.WINDOW.fullmatch(title):
            return None
        return headings.resolve_window((node, title), [], None, meta)

    ranged = [c for c in headers if c.covers(amount) and headings.WINDOW.fullmatch(c.text)]
    if ranged:
        if len(ranged) != 1:
            return None
        return window(ranged[0].node, ranged[0].text)
    year_heads = [c for c in headers if c.covers(amount) and core.YEAR.fullmatch(c.text)]
    annual = [c for c in headers if c.covers(amount) and headings.ANNUAL.fullmatch(c.text)]
    if year_heads or annual:
        if len(year_heads) != 1 or len(annual) != 1 or meta["form"] != "10-K":
            return None
        year, title = year_heads[0], annual[0]
        end = date.fromisoformat(meta["report_date"])
        descriptor = headings.ANNUAL.fullmatch(title.text)
        if int(year.text) != end.year or (core.MONTH.get(descriptor[1].casefold()), int(descriptor[2])) != (end.month, end.day):
            return None
        return headings.period_start(end, 12), end, {"period": core.proof(title.node), "year": core.proof(year.node)}
    row_periods = [c for h in headers if PERIOD_COL.fullmatch(h.text) for c in row if h.covers(c)]
    if row_periods:
        if len(row_periods) != 1:
            return None
        return window(row_periods[0].node, row_periods[0].text)
    # A single-window caption may govern a simple amount column.
    if any(headings.WINDOW.search(c.text) or re.search(r"\b(?:19|20)\d{2}\b", c.text) for c in headers):
        return None
    dates = list(headings.WINDOW.finditer(intro[1]))
    return window(intro[0], dates[0][0]) if len(dates) == 1 else None


def table_facts(table, event, meta, policy):
    rows = [[c for c in row if not hidden(c.node) and not any(
        hidden(el) for el in c.node.xpath(".//*[@hidden or @style]"))] for row in core.grid(table)]
    rows = [row for row in rows if row]
    # Multi-period rows may contain two different events. Event name and dollar
    # amount must fall in the same horizontal group of the table.
    name = event.split(" ", 1)[-1]
    direct = re.compile(rf"(?:{re.escape(event)}|{re.escape(name)})(?:\s*\((20\d{{2}}|19\d{{2}})\))?", I)
    event_rows = [(i, c) for i, row in enumerate(rows) for c in row if direct.fullmatch(c.text)]
    if not event_rows:
        return []
    first = next((i for i, row in enumerate(rows) if any(re.match(r"^(?:(?:Hurricane|Tropical Storm|Typhoon)\s)", c.text, I)
                                                       for c in row) or any(direct.fullmatch(c.text) for c in row)), None)
    if first is None:
        return []
    headers = [c for row in rows[:first] for c in row]
    event_columns = [c for c in headers if EVENT_COL.fullmatch(c.text)]
    if not event_columns:
        return []
    blocks, enclosing = context(table)
    end = date.fromisoformat(meta["report_date"])
    intro = issuer_context(blocks, enclosing, end)
    if not intro:
        return []
    out = []
    for i, label in event_rows:
        if i < first:
            continue
        matches = [c for c in event_columns if c.covers(label)]
        if len(matches) != 1:
            continue
        event_col = matches[0]
        next_event = min((c.start for c in event_columns if c.start > event_col.start), default=99999)
        group = [c for c in headers if c.start >= event_col.start and c.stop <= next_event]
        dates = [c for c in headers if DATE_COL.fullmatch(c.text) and c.stop <= event_col.start]
        event_date = None
        vintage = direct.fullmatch(label.text)[1]
        if vintage and int(vintage) > end.year:
            continue
        if dates:
            date_col = max(dates, key=lambda c: c.start)
            event_date = next((c for c in rows[i] if date_col.covers(c)), None)
            if event_date is None:
                continue
            dated = re.fullmatch(r"([a-z]+)(?: \d{1,2},?)?\s+((?:19|20)\d{2})", event_date.text, I)
            if not dated or dated[1].casefold() not in core.MONTH:
                continue
            year, month = int(dated[2]), core.MONTH[dated[1].casefold()]
            if (year, month) > (end.year, end.month) or (vintage and year != int(vintage)):
                continue
            vintage = str(year)
        for amount in rows[i]:
            if amount.start < event_col.stop or amount.stop > next_event or not core.AMOUNT.fullmatch(amount.text):
                continue
            path = [c for c in group if c.covers(amount)]
            measures = [c for c in path if LOSS.search(c.text) and not UNSAFE.search(c.text)]
            if len(measures) != 1 or any(UNSAFE.search(c.text) for c in path):
                continue
            metric, = measures
            if any(not (c is metric or headings.WINDOW.fullmatch(c.text) or USD_UNIT.search(c.text)
                        or core.YEAR.fullmatch(c.text) or headings.ANNUAL.fullmatch(c.text)
                        or c.text in ("$", "USD")) for c in path):
                continue
            basis = basis_for(metric, intro, event)
            if not basis:
                continue
            mode, measure, anchor = basis
            # Units can live on the global title row, the event label or the numeric column.
            units = [c for c in headers if c in path or c.covers(label)]
            unit = monetary_unit(units, intro, policy)
            period = period_for(group, rows[i], amount, meta, intro)
            evidence = {"event_row": core.proof(label.node), "column": core.proof(metric.node),
                        "event_header": core.proof(event_col.node), "basis": anchor,
                        "measure": core.proof(metric.node), "scope": core.proof(intro[0])}
            footprint = f"event in {vintage}" if vintage else "event"
            if event_date:
                evidence["event_date"] = core.proof(event_date.node)
            observation = core.cell_record(event, footprint, measure, mode, "consolidated", evidence,
                                           period, amount, unit, False)
            if observation:
                out.append(observation)
    return out


def locate(raw, event, metadata):
    if not EVENT_NAME.fullmatch(event):
        return []
    doc = html.fromstring(raw, parser=html.HTMLParser(encoding="utf-8"))
    report_currency = None
    for node in doc.xpath("//p[not(.//div or .//p or .//table)]|//div[not(.//div or .//p or .//table)]"):
        if (match := CURRENCY_POLICY.search(core.visible(node))) and not hidden(node):
            report_currency = core.proof(node, match[0])
            break
    output = []
    for table in doc.xpath("//table[not(.//table)]"):
        if hidden(table):
            continue
        if event.split(" ", 1)[-1].casefold() in " ".join(table.itertext()).casefold():
            output.extend(table_facts(table, event, metadata, report_currency))
    return output
