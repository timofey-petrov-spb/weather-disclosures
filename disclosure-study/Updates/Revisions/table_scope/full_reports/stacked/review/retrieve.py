"""Rank short storm-related source passages for a human reviewing a complete filing."""
import re
from lxml import html

K = 3
MAX_CHARS = 540
MONEY = re.compile(r"\$\s*[\d,.]+|\b[\d,.]+\s+(?:thousand|million|billion)\b", re.I)
NUMBER = re.compile(r"\b\d[\d,]*(?:\.\d+)?\b")
LOSS = re.compile(r"\bloss(?:es)?\b|\bclaims?\b", re.I)
BASIS = re.compile(r"\bnet\b|\bgross\b|\bincurred\b|loss adjustment", re.I)
HURRICANE = re.compile(r"\bHurricane\s+([A-Z][a-z]+)")
BLOCKS = "//tr | //p[not(ancestor::tr)] | //li[not(ancestor::tr)] | //div[not(ancestor::tr)]"
HIDDEN = re.compile(r"display\s*:\s*none|visibility\s*:\s*hidden", re.I)


def visible(node):
    return " ".join(node.text_content().split())


def hidden(node):
    return any(n.get("hidden") is not None or HIDDEN.search(n.get("style", ""))
               or str(n.tag).lower() in ("ix:hidden", "ix:header") for n in (node, *node.iterancestors()))


def passage(text, match):
    if len(text) <= MAX_CHARS:
        return 0, text
    start = min(max(0, match.start() - MAX_CHARS // 3), len(text) - MAX_CHARS)
    return start, text[start:start + MAX_CHARS]


def classify(snippet, label, table_context, event, inherited):
    row = table_context is not None
    local = snippet if not row else label
    counts = len(NUMBER.findall(snippet))
    score = 0
    if row:
        score += 4 if re.fullmatch(r"(?:Hurricane\s+)?" + re.escape(event) + r"[\s*:()\d-]*", label, re.I) else 0
        score += 3 if counts and LOSS.search(table_context) else 0
        score += 2 if inherited and re.search(r"\ball lines\b|\btotal\b", label, re.I) else 0
        score -= 4 if not counts else 0
    if LOSS.search(snippet):
        score += 4
    if MONEY.search(snippet):
        score += 3
    if BASIS.search(snippet):
        score += 1
    other = {x.casefold() for x in HURRICANE.findall(local)} - {event.casefold()}
    if other or re.search(r"\bhurricanes\b|\btogether\b|\bcombined\b", local, re.I):
        score -= 2
    if re.search(r"per share|loss ratio|premiums written", snippet, re.I) and not LOSS.search(label):
        score -= 1
    return score


def select(raw, event):
    """Return at most K excerpts per policy, in document order or ranked by loss evidence."""
    term = re.sub(r"^Hurricane\s+", "", event.strip(), flags=re.I)
    if not re.fullmatch(r"[A-Za-z]+(?:[- ][A-Za-z]+)*", term):
        raise ValueError(f"Invalid event: {event}")
    storm = re.compile(r"(?<![A-Za-z])" + re.escape(term) + r"(?![A-Za-z])", re.I)
    doc = html.fromstring(raw)
    tree = doc.getroottree()
    output, seen = [], set()
    tables = {}
    for node in doc.xpath(BLOCKS):
        row = node.tag == "tr"
        if row and node.xpath(".//table"):
            continue
        if not row and node.xpath(".//p|.//div|.//li|.//table"):
            continue
        if hidden(node) or any(hidden(el) for el in node.xpath(".//*[@hidden or @style or local-name()='ix:hidden']")):
            continue
        text = visible(node)
        match = storm.search(text)
        context, inherited = None, False
        label = text
        if row:
            table = next(node.iterancestors("table"), None)
            if table is None:
                continue
            if table not in tables:
                first = table.xpath("./tr|./thead/tr|./tbody/tr")[:6]
                tables[table] = [" ".join(visible(el) for el in first)[:650], False]
            context, active = tables[table]
            cells = [visible(c) for c in node.xpath("./td|./th") if visible(c)]
            label = cells[0] if cells else ""
            if len(cells) == 1:
                if match:
                    tables[table][1] = True
                elif HURRICANE.search(label) or re.match(r"^(?:Tropical Storm|Typhoon|Earthquake|Total catastrophes)\b", label, re.I):
                    tables[table][1] = False
            inherited = active and bool(re.fullmatch(r"(?:all lines|total|consolidated)", label, re.I))
        if not match and not inherited:
            continue
        first = match or re.match(r".", text)
        if first is None:
            continue
        start, snippet = passage(text, first)
        fingerprint = (snippet.casefold(), context if row else None)
        if fingerprint in seen:
            continue
        seen.add(fingerprint)
        output.append({"xpath": tree.getpath(node), "start": start, "end": start + len(snippet), "text": snippet,
                       "kind": "row" if row else "paragraph", "score": classify(snippet, label, context, term, inherited)})
    return {"document_order": output[:K], "ranked": sorted(output, key=lambda x: -x["score"])[:K]}

