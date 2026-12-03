"""Show the HTML headers above each printed value in an analyst-selected table row."""
import argparse
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import re
import sys

from lxml import html

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
import locator

NUMBER = re.compile(r"(?:[($+\-−–]|\s)*\d[\d,]*(?:\.\d+)?\s*%?\s*\)?")
MISSING = {"—", "–", "-", "n/a", "n.a.", "na"}
TIME = re.compile(r"\b(?:19\d\d|20\d\d|(?:months?|years?|quarters?)\s+end(?:ed|ing)|as of|"
                  r"january|february|march|april|may|june|july|august|"
                  r"september|october|november|december)\b", re.I)
MEASURE = re.compile(r"\b(?:loss(?:es)?|incurred|ultimate|reserves?|development|"
                     r"assets?|liabilit(?:y|ies)|expenses?|revenues?|premiums?|income)\b", re.I)
UNITS = re.compile(r"\bin (?:thousands|millions|billions)\b|[$£€]\s*in\b", re.I)


def entry_kind(text):
    if not text:
        return "blank"
    if text.casefold() in MISSING:
        return "missing"
    if NUMBER.fullmatch(text):
        return "percentage" if "%" in text else "number"
    return "text"


def is_data_row(cells):
    """Distinguish a labeled body row from years in a header or a section title."""
    return len(cells) > 1 and any(
        entry_kind(c.text) in {"number", "percentage", "missing"}
        and not locator.YEAR.fullmatch(c.text) for c in cells[1:]
    )


def inspect_row(document, row_xpath, header_rows=None, header_start=1):
    matched = document.xpath(row_xpath)
    if len(matched) != 1 or getattr(matched[0], "tag", None) != "tr":
        raise ValueError("Select exactly one HTML table row with its XPath")
    row = matched[0]
    table = row.getparent()
    if table.tag in {"thead", "tbody", "tfoot"}:
        table = table.getparent()
    if table.tag != "table" or row.xpath(".//table"):
        raise ValueError("Select a leaf row belonging directly to a table or row group")

    # The shared grid counts empty TDs in their real positions but normally
    # returns only nonempty cells. Mark target-row blanks in a private copy
    # to recover their spans; read all displayed text and paths from the original.
    layout_table = deepcopy(table)
    rows = table.xpath(locator.ROWS)
    layout_rows = layout_table.xpath(locator.ROWS)
    target_index = rows.index(row)
    original = {}
    for orig_row, layout_row in zip(rows, layout_rows):
        for source, layout in zip(orig_row.xpath("./td|./th"), layout_row.xpath("./td|./th")):
            original[layout] = source
            if orig_row == row and not locator.visible(source):
                layout.text = "_blank_"
    grid = locator.grid(layout_table)
    body = next((r for r in grid if r[0].node.getparent() == layout_rows[target_index]), None)
    if body is None:
        raise ValueError("Empty or unsupported table grid")

    def index(cells):
        return layout_rows.index(cells[0].node.getparent())

    before = [r for r in grid if index(r) < target_index]
    if header_rows is not None:
        start = header_start - 1
        end = start + header_rows
        if not 0 <= start <= end <= target_index:
            raise ValueError("Header row count must end before the selected data row")
        headers = [r for r in before if start <= index(r) < end]
        boundary = "explicit physical row range"
    elif header_start != 1:
        raise ValueError("Specify --header-rows when using --header-start")
    elif any(r[0].node.getparent().getparent().tag == "thead" for r in before):
        headers = [r for r in before if r[0].node.getparent().getparent().tag == "thead"]
        boundary = "HTML thead"
    else:
        first_body = next((index(r) for r in before if is_data_row(r)), target_index)
        headers = [r for r in before if index(r) < first_body]
        for r in before:
            if index(r) > first_body and len(r) > 1 and not is_data_row(r) and any(
                TIME.search(c.text) or c.node.tag == 'th' for c in r[1:]
            ):
                raise ValueError("Possible later column headers; choose --header-start and --header-rows")
        boundary = "inferred initial header rows"
    tree = document.getroottree()

    def detail(cell):
        n = original[cell.node]
        return {"text": locator.visible(n), "xpath": tree.getpath(n),
                "first_column": cell.start + 1, "last_column": cell.stop}

    result = {"row_xpath": tree.getpath(row), "header_selection": boundary,
              "row_labels": [], "values": [], "blanks": [], "unit_notes": []}
    header_cells = [c for r in headers for c in r]
    result["unit_notes"] = [detail(c) for c in header_cells if UNITS.search(c.text)]
    cited_headers = {h["xpath"] for h in result["unit_notes"]}
    for cell in body:
        item = detail(cell)
        kind = entry_kind(item["text"])
        if kind == "text" or original[cell.node].get("scope") in {"row", "rowgroup"}:
            result["row_labels"].append(item)
        elif kind == "blank":
            result["blanks"].append(item)
        else:
            item["kind"] = kind
            item["headers"] = []
            for h in header_cells:
                if (h.covers(cell) and h.node.get("scope") not in {"row", "rowgroup"}
                        and not re.fullmatch(r"[\s'’*]+", h.text)):
                    header = detail(h)
                    header["describes_measure"] = bool(MEASURE.search(h.text))
                    header["describes_period"] = bool(TIME.search(h.text))
                    item["headers"].append(header)
                    cited_headers.add(header["xpath"])
            result["values"].append(item)
    result["header_rows"] = [index(r) + 1 for r in headers
                             if any(tree.getpath(original[c.node]) in cited_headers for c in r)]
    return result


def view(raw, row_xpath, header_rows=None, header_start=1):
    doc = html.fromstring(raw, parser=html.HTMLParser(encoding="utf-8"))
    return {"source_sha256": sha256(raw).hexdigest(),
            **inspect_row(doc, row_xpath, header_rows, header_start)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("html", type=Path)
    parser.add_argument("row_xpath")
    parser.add_argument("--header-rows", type=int,
                        help="Use N physical rows as the header (overrides inference)")
    parser.add_argument("--header-start", type=int, default=1,
                        help="First physical header row, one-based (default 1)")
    args = parser.parse_args()
    print(json.dumps(view(args.html.read_bytes(), args.row_xpath, args.header_rows, args.header_start),
                     indent=2, ensure_ascii=False))
