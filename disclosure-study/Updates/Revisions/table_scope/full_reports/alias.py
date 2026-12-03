"""Resolve a catastrophe code only from a named definition local to a table."""
import re
from collections import defaultdict


CODE_LABEL = (r"(?:PCS(?:\s+(?:cat(?:astrophe)?|event))?|cat(?:astrophe)?(?:\s+event)?)"
              r"\.?\s*(?:(?:code|number|no\.?|id)\s*)?[#:\-]?\s*")
CODE = CODE_LABEL + r"(?P<code>\d{1,8})"
NAME = r"(?:hurricane|tropical\s+storm|super\s?storm|typhoon|cyclone)\s+(?P<name>[a-zA-Z]+(?:-[a-zA-Z]+)?)"
FORWARD = re.compile(r"\b" + NAME + r"\s*\(\s*" + CODE + r"\s*\)", re.I)
REVERSE = re.compile(r"\b" + CODE + r"\s*\(\s*" + NAME + r"\s*\)", re.I)
ANY_CODE = re.compile(r"\b" + CODE + r"\b", re.I)
ANY_NAME = re.compile(r"\b" + NAME + r"\b", re.I)
JOINED_NAME = re.compile(r"\b" + NAME + r"\s*(?:,?\s*(?:and|or|and/or)|[/&+,])\s*$", re.I)
JOINED_CODE = re.compile(r"\b" + CODE + r"\s*(?:,?\s*(?:and|or|and/or)|[/&+,])\s*$", re.I)
MONTH = r"(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?|Jul(?:y)?|Aug(?:ust)?|Sept?(?:ember)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)\.?"
DAY = r"(?:0?[1-9]|[12]\d|3[01])"
DATE = MONTH + r"\s+" + DAY + r"(?:\s*[-–—]\s*(?:" + MONTH + r"\s+)?" + DAY + r")?(?:,?\s+\d{4})?"
ROW_CODE = re.compile(CODE + r"(?:\s*\(\s*" + DATE + r"\s*\))?", re.I)
FORWARD_CUE = re.compile(r"\b(?:following\s+table|table\s+(?:immediately\s+)?below)\b", re.I)
BACKWARD_CUE = re.compile(r"\b(?:preceding\s+table|table\s+(?:immediately\s+)?above)\b", re.I)
DENIAL = re.compile(r"\b(?:not|incorrectly|erroneously|mistakenly|misidentified|excluded)\b(?:\s+[a-z-]+){0,4}\s*$", re.I)
GROUP = re.compile(r"\b(?:and|or|combined|pooled|including)\b|[/+,;&]", re.I)
BREAKS = {"table", "section", "article", "hr", "header", "footer", "nav", "h1", "h2", "h3", "h4", "h5", "h6"}


def row_code(text):
    """Recognize a single code label plus an optional printed date, never a pooled row."""
    match = ROW_CODE.fullmatch(" ".join(text.split()))
    return match["code"] if match else None


def normalized(node):
    return " ".join(node.text_content().split())


def adjacent(node, after):
    """Cross a layout-only wrapper, never another substantive block or section."""
    while node is not None:
        sibling = node.getnext() if after else node.getprevious()
        while sibling is not None:
            if isinstance(sibling.tag, str):
                if sibling.tag in BREAKS or normalized(sibling):
                    return sibling
            sibling = sibling.getnext() if after else sibling.getprevious()
        parent = node.getparent()
        if parent is None or parent.tag != "div" or parent.text and parent.text.strip():
            return None
        if any(c is not node and (c.tag in BREAKS or normalized(c)) for c in parent if isinstance(c.tag, str)):
            return None
        if any(c.tail and c.tail.strip() for c in parent):
            return None
        node = parent
    return None


def local_notes(table):
    for caption in table.xpath("./caption"):
        yield caption, "table_caption"
    for after, relation in ((False, "before_table"), (True, "after_table")):
        block = adjacent(table, after)
        if block is None or block.tag not in {"div", "p", "span", "aside", "small"}:
            continue
        if any(el.tag in BREAKS or el.tag in {"p", "div"} for el in block.iterdescendants()):
            continue
        content = normalized(block)
        if after and FORWARD_CUE.search(content):
            continue
        if not after and not FORWARD_CUE.search(content):
            continue
        # A note between two tables may describe the next one.
        following = adjacent(block, True) if after else None
        if following is not None and (following.tag == "table" or following.find(".//table") is not None):
            if not BACKWARD_CUE.search(content):
                continue
        yield block, relation


def bindings(table, event):
    """Map table row codes to unambiguous definitions of one requested named storm.

    The evidence quote and offsets refer to the whitespace-normalized text of the
    cited element. Dollar figures in the note play no part in this mapping.
    """
    target = re.sub(r"^(?:hurricane|tropical\s+storm|super\s?storm|typhoon|cyclone)\s+", "",
                    event.strip(), flags=re.I).casefold()
    codes = {code for cell in table.xpath("./tr/td|./tr/th|./tbody/tr/td|./tbody/tr/th|./thead/tr/th")
             if (code := row_code(normalized(cell)))}
    if not codes:
        return {}
    by_name = defaultdict(set)
    by_code = defaultdict(set)
    proofs = {}
    disputed = set()
    tree = table.getroottree()
    for node, relation in local_notes(table):
        content = normalized(node)
        for pattern, joined in ((FORWARD, JOINED_NAME), (REVERSE, JOINED_CODE)):
            for match in pattern.finditer(content):
                code, name = match["code"], match["name"].casefold()
                prefix = content[:match.start()]
                if joined.search(prefix) or DENIAL.search(prefix):
                    disputed.add(code)
                    continue
                by_name[name].add(code)
                by_code[code].add(name)
                quote = match[0]
                proofs.setdefault((code, name), {
                    "code": code, "event": event, "text": quote, "quote": quote,
                    "xpath": tree.getpath(node), "start": match.start(), "end": match.end(),
                    "relation": relation, "table_xpath": tree.getpath(table),
                })
        # Detect a parenthesized group that names multiple events for one code.
        for group in re.finditer(r"\b" + CODE + r"\s*\(([^()]*)\)", content, re.I):
            if ANY_NAME.search(group[2]) and GROUP.search(group[2]):
                disputed.add(group["code"])
        for group in re.finditer(r"\b" + NAME + r"\s*\(([^()]*)\)", content, re.I):
            listed = ANY_CODE.findall(group[2])
            if listed and GROUP.search(group[2]):
                disputed.update(listed)
    if len(by_name[target]) != 1:
        return {}
    code = next(iter(by_name[target]))
    if code not in codes or code in disputed or by_code[code] != {target}:
        return {}
    return {code: proofs[code, target]}
