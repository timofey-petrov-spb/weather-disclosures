"""Accept a numbered storm-row footnote only when it limits losses to the filing date."""
from datetime import date
import re

from lxml import html

import incurred

core = incurred.core
MARK = re.compile(r"\s*\((\d{1,2})\)\s*$")
STORM = re.compile(r"\b(?:Hurricanes?|Tropical Storms?|Typhoons?)\s+[A-Z][a-z-]+")
QUALIFIER = re.compile(r"\b(?:except|exclud\w*|gross|net|retained|recover\w*|reinsur\w*|ceded|tax|"
                       r"premium\w*|paid|industry[- ]wide|allocated|segment|subsidiar\w*|"
                       r"incremental|forecast|hypothetical|not|no|less than|approximately)\b", re.I)
CUTOFF = re.compile(r"\b(?:include|includes|included|reflect|reflects|reflected)\s+only\s+"
                    r"(?:those\s+)?losses incurred (?:through|up to and including)\s+"
                    r"([a-z]+)\s+(\d{1,2}),?\s+((?:19|20)\d{2})"
                    r"(?:,\s*(?:the (?:date of the financial statements|reporting date|quarter end)))?\s*\.?$", re.I)


def cutoff_note(notes, marker, event, end):
    matching = [(n, text) for n, text in notes if re.match(r"^\(\s*" + marker + r"\s*\)", text)]
    if len(matching) != 1:
        return None
    node, text = matching[0]
    named = {v.casefold() for v in STORM.findall(text)}
    if named != {event.casefold()} or QUALIFIER.search(text):
        return None
    if re.search(re.escape(event) + r"\s*(?:,|\band\b|\bor\b)\s*(?:[A-Z][a-z-]+)", text):
        return None
    sentences = re.split(r"(?<=[.!?])\s+", text)
    # Bind the date to the company's accounting sentence rather than an
    # external agency's coverage dates, which can run past quarter-end.
    proofs = []
    for sentence in sentences:
        match = CUTOFF.search(sentence)
        if match and re.search(r"\b(?:table|reported losses|our losses|company['’]s losses)\b", sentence, re.I):
            proofs.append((sentence, match))
    if len(proofs) != 1 or proofs[0][0] != sentences[-1]:
        return None
    sentence, match = proofs[0]
    if (core.MONTH.get(match[1].casefold()), int(match[2]), int(match[3])) != (end.month, end.day, end.year):
        return None
    return {"event_footnote": core.proof(node, text), "loss_cutoff": core.proof(node, sentence)}


def locate(raw, event, source):
    if not incurred.tables.EVENT_NAME.fullmatch(event):
        return []
    document = html.fromstring(raw, parser=html.HTMLParser(encoding="utf-8"))
    currency = incurred.reporting_dollar(document)
    end = date.fromisoformat(source["report_date"])
    label = re.compile(rf"(?:\d+[A-Za-z]?\s*[-–—:]\s*)?{re.escape(event)}", re.I)
    result = []
    for table in document.xpath("//table[not(.//table)]"):
        if incurred.tables.hidden(table) or event.casefold() not in " ".join(table.itertext()).casefold():
            continue
        notes = incurred.nearby(table, False)
        validated = {}
        for row in core.grid(table):
            cell = row[0]
            m = MARK.search(cell.text)
            if cell.start != 0 or not m or not label.fullmatch(cell.text[:m.start()]):
                continue
            if incurred.tables.hidden(cell.node) or any(incurred.tables.hidden(n) for n in cell.node.xpath(".//*[@hidden or @style]")):
                continue
            evidence = cutoff_note(notes, m[1], event, end)
            if not evidence:
                continue
            source_label = core.proof(cell.node)
            validated[source_label["xpath"]] = {"event_row": source_label, **evidence}
            # Only the private parsed copy is normalized. Cell attributes and
            # all financial cells are preserved, and evidence uses the original row.
            for child in list(cell.node):
                cell.node.remove(child)
            cell.node.text = cell.text[:m.start()]
        if validated:
            for obs in incurred.candidates(table, event, source, currency):
                row_evidence = validated.get(obs["evidence"]["event_row"]["xpath"])
                if row_evidence:
                    obs["evidence"].update(row_evidence)
                    result.append(obs)
    return result
