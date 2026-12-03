"""Build bounded, source-linked evidence packets for a separate, blinded reading."""
from hashlib import sha256
from pathlib import Path
import re
import sys

from run import MIXED
sys.path.insert(0, str(MIXED.parent.parent))
import locator
from lxml import html

K = 8
WORD_LOSS = re.compile(r"\b(?:loss(?:es)?|LAE|claims?|incurred|catastrophe)\b", re.I)
BASIS = re.compile(r"\b(?:net|gross|before reinsurance|after reinsurance)\b", re.I)
DOLLAR = re.compile(r"\$\s*[\d,.]+|\b[\d,.]+\s*(?:million|thousand|billion)\b", re.I)
NUMBER = re.compile(r"\b\d[\d,.]*\b")
BLOCK = "//tr[not(.//table)]|//p[not(ancestor::table or .//div or .//p or .//table)]|//div[not(ancestor::table or .//div or .//p or .//table)]|//li[not(ancestor::table or .//div or .//p or .//table)]"
AROUND = "(self::div or self::p or self::caption or self::h2 or self::h3 or self::h4) and not(ancestor::table or .//table or .//p or .//div)"
HIDDEN = re.compile(r"display\s*:\s*none|visibility\s*:\s*hidden", re.I)


def excluded(n):
    return any(el.get("hidden") is not None or HIDDEN.search(el.get("style", "")) or
               str(el.tag) in ("ix:hidden", "ix:header") for el in (n, *n.iterancestors()))


def line(node):
    if node.tag != "tr":
        return locator.visible(node)
    return " | ".join(locator.visible(c) for c in node.xpath("./td|./th") if locator.visible(c))


def cut(text, center, cap):
    start = min(max(0, center - cap // 2), max(0, len(text) - cap))
    return text[start:start + cap]


def build(data, event):
    doc = html.fromstring(data)
    tree = doc.getroottree()
    storm = re.compile(r"(?<![A-Za-z])" + re.escape(event.split()[-1]) + r"(?![A-Za-z])", re.I)
    candidates, pool, tables = [], set(), {}
    for node in doc.xpath(BLOCK):
        if excluded(node):
            continue
        row = node.tag == "tr"
        context = []
        text = line(node)
        matches = list(storm.finditer(text))
        direct = bool(matches)
        if row:
            table = next(node.iterancestors("table"), None)
            if table is None:
                continue
            if table not in tables:
                first = table.xpath("./tr|./thead/tr|./tbody/tr")[:7]
                intro = [line(n) for n in reversed(table.xpath(f"preceding::*[{AROUND}][position() <= 3]")) if not excluded(n)]
                header = [" ".join(line(n).split()) for n in first if line(n)]
                tables[table] = (intro, header)
            intro, header = tables[table]
            if not direct and not (any(storm.search(x) for x in header[:4]) and WORD_LOSS.search(text) and NUMBER.search(text)):
                continue
            context = [x[-420:] for x in intro if x] + [x[:350] for x in header if x != text]
        elif not direct:
            continue
        for match in matches or [None]:
            window = cut(text, match.start() if match else 0, 1000)
            if not window or window in pool:
                continue
            pool.add(window)
            neighborhood = cut(text, match.start() if match else 0, 310)
            props = neighborhood + " " + (" ".join(context) if row else "")
            merit = (4 * bool(DOLLAR.search(neighborhood)) + 3 * bool(WORD_LOSS.search(props))
                     + 2 * bool(BASIS.search(props)) + int(direct) + 2 * (row and bool(NUMBER.search(text))))
            if not row and not WORD_LOSS.search(window) and not DOLLAR.search(window):
                merit -= 2
            candidates.append((merit, row, node, window, context, len(candidates)))
    # Reserve room for both early mentions and later financially specific observations.
    chosen = sorted(candidates, key=lambda x: -x[0])[:max(K-2, 0)]
    chosen += [c for c in candidates if c not in chosen][:K-len(chosen)]
    cards = []
    for _, row, node, body, context, order in sorted(chosen, key=lambda c: c[-1]):
        if not row:
            nearby = node.xpath(f"preceding::*[{AROUND}][1]|following::*[{AROUND}][1]")
            context = [line(n)[-440:] if i == 0 else line(n)[:440] for i,n in enumerate(nearby) if not excluded(n)]
        cards.append({"card": len(cards) + 1, "kind": "row" if row else "text", "xpath": tree.getpath(node),
                      "body": body, "context": context})
    return cards


def make(case, directory):
    packet = {k: case[k] for k in ("id", "issuer", "event")}
    for side in ("before", "after"):
        meta = case[side]
        raw = (directory / (meta["accession"] + ".htm")).read_bytes()
        if sha256(raw).hexdigest() != meta["sha256"]:
            raise ValueError("Wrong original")
        packet[side] = {"form": meta["form"], "report_date": meta["report_date"],
                        "accession": meta["accession"], "cards": build(raw, case["event"])}
    return packet
