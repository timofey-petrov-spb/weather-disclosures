"""Recover one CenterPoint Hurricane Beryl table row from the complete annual report PDF."""

import argparse
from bisect import bisect_right
import hashlib
import json
from pathlib import Path
import re

import pdfplumber


PDF_SHA256 = "e1a9238228a71bafffdad8c71082a7136a90b0705938d1726047239fd2bf9feb"
PDF_URL = "https://www.annualreports.com/HostedData/AnnualReportArchive/c/NYSE_CNP_2024.pdf"
SEC_URL = "https://www.sec.gov/Archives/edgar/data/1130310/000113031025000040/cnp-20241231.htm"
CASE_ID = "B06"
COMPANY = "CenterPoint Energy"
EVENT = "Hurricane Beryl"
ROW_START = "Estimated restoration costs associated with " + EVENT
UNIT = "(in millions)"
CAPEX = "Estimated capital expenditures"
HEADING = "principal anticipated cash requirements for"
VALUE = re.compile(r"\d[\d,]*|\u2014")
FOOTNOTE = re.compile(r"\((\d+)\) Represents cash requirements associated with estimated storm restoration costs for (\d{4})\.")


def only(items, detail):
    if len(items) != 1:
        raise ValueError(f"{detail}: expected one match, discovered {len(items)}")
    return items[0]


def bbox(record):
    return [round(record[axis], 3) for axis in ("x0", "top", "x1", "bottom")]


def row_cells(words, line, left_edges):
    """Split one visual row at the left currency edges of its numeric columns."""
    cells = [[] for _ in range(len(left_edges) + 1)]
    for word in words:
        if line["top"] - 0.6 <= word["top"] < line["bottom"]:
            index = bisect_right(left_edges, word["x0"] + 0.5)
            if index < len(left_edges) and word["x1"] > left_edges[index] + 0.5:
                raise ValueError("A word crosses a numeric column boundary")
            cells[index].append(word)
    return cells


def joined(words):
    return " ".join(word["text"] for word in words)


def extract_page(page):
    view = page.dedupe_chars(tolerance=0.5)
    lines = view.extract_text_lines(return_chars=False)
    hits = [index for index, row in enumerate(lines) if row["text"].startswith(ROW_START)]
    if not hits:
        return None

    target = only(hits, "matching Beryl rows on the page")
    unit = only([index for index in range(max(0, target - 6), target)
                 if lines[index]["text"] == UNIT], "table unit line")
    capex = only([index for index in range(unit + 1, target)
                  if lines[index]["text"].startswith(CAPEX)], "monetary anchor row")
    heading = only([row for row in lines[max(0, unit - 7):unit]
                    if HEADING in row["text"]], "table heading")
    words = view.extract_words()
    left_edges = sorted(word["x0"] for word in words
                        if word["text"] == "$"
                        and abs(word["top"] - lines[capex]["top"]) < 0.6)
    if len(left_edges) != 3:
        raise ValueError("Expected three currency-marked numeric columns")

    # Recover the stacked labels from the same x intervals as the data cells.
    label_words = [[] for _ in left_edges]
    for line in lines[unit - 2:unit]:
        row = row_cells(words, line, left_edges)
        if row[0]:
            raise ValueError("Unexpected row label in the company heading")
        for column, cell in zip(label_words, row[1:]):
            column.extend(cell)
    labels = [joined(column) for column in label_words]
    if labels != ["CenterPoint Energy", "Houston Electric", "CERC"]:
        raise ValueError(f"Unrecognized company columns: {labels}")

    capex_cells = row_cells(words, lines[capex], left_edges)
    targets = row_cells(words, lines[target], left_edges)
    label = joined(targets[0])
    marker = re.fullmatch(re.escape(ROW_START) + r" \((\d+)\)", label)
    if not marker or any(len(cell) != 1 or not VALUE.fullmatch(cell[0]["text"]) for cell in targets[1:]):
        raise ValueError("The target row is incomplete or has an ambiguous number")

    footnote = only([row for row in lines[target + 1:target + 10]
                     if (match := FOOTNOTE.fullmatch(row["text"])) and match[1] == marker[1]],
                    "matching restoration footnote")
    period = int(FOOTNOTE.fullmatch(footnote["text"])[2])
    if f"for {period} " not in heading["text"]:
        raise ValueError("The heading and restoration footnote disagree about the period")

    column = labels.index(COMPANY)
    raw_amount = targets[column + 1][0]["text"]
    if not raw_amount.isascii() or not raw_amount.replace(",", "").isdigit():
        raise ValueError("The selected company cell does not contain a numeric amount")
    currency = capex_cells[column + 1]
    if len(currency) != 2 or currency[0]["text"] != "$" or not VALUE.fullmatch(currency[1]["text"]):
        raise ValueError("No matching dollar marker in the selected column")

    printed = [int(line["text"]) for line in lines
               if line["top"] > page.height * 0.93 and re.fullmatch(r"\d+", line["text"])]
    excerpt = "\n".join([
        heading["text"], labels[column], lines[unit]["text"],
        f"{joined(capex_cells[0])} | {joined(currency)}",
        f"{label} | {raw_amount}", footnote["text"],
    ])
    return {
        "pdf_page": page.page_number,
        "printed_page": only(printed, "printed page number"),
        "heading": heading["text"],
        "currency_marked_row_label": joined(capex_cells[0]),
        "units": lines[unit]["text"],
        "row_label": label,
        "columns": [
            {
                "header": name,
                "body": targets[index + 1][0]["text"],
                "currency_anchor": joined(capex_cells[index + 1]),
                "body_bbox_points": bbox(targets[index + 1][0]),
            }
            for index, name in enumerate(labels)
        ],
        "footnote": footnote["text"],
        "period": period,
        "usd": int(raw_amount.replace(",", "")) * 1_000_000,
        "normalized_excerpt": excerpt,
    }


def audit(path):
    with path.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    if digest != PDF_SHA256:
        raise ValueError("Input bytes do not match the identified annual report PDF")

    candidates = []
    matches = {}
    with pdfplumber.open(path) as document:
        page_count = len(document.pages)
        for page in document.pages:
            try:
                # The exact row phrase is a locator. The decision still uses column coordinates.
                if ROW_START not in page.extract_text_simple():
                    continue
                candidates.append(page.page_number)
                match = extract_page(page)
                if match is not None:
                    key = (page.page_number, match["row_label"])
                    matches.setdefault(key, match)
            finally:
                page.close()
    match = only(list(matches.values()), "verified table matches across complete document")
    excerpt = match.pop("normalized_excerpt")
    return {
        "source": {
            "pdf_url": PDF_URL,
            "pdf_sha256": digest,
            "file_bytes": path.stat().st_size,
            "pdf_page_count": page_count,
            "candidate_pages": sorted(set(candidates)),
            "sec_10k_url": SEC_URL,
            "sec_accession": "0001130310-25-000040",
        },
        "recovered_table": match,
        "items": [{
            "id": CASE_ID, "issuer": COMPANY, "event": EVENT, "url": SEC_URL,
            "published": "2025-02-20T06:05:52-05:00", "text": excerpt,
        }],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pdf", type=Path, help="Complete annual report PDF with the known SHA-256 digest")
    parser.add_argument("output", type=Path, help="JSON audit and context-extractor input")
    args = parser.parse_args()
    result = audit(args.pdf)
    args.output.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
