"""Audit the financial measure named in a sealed answer, in addition to its numbers."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

from review_score import score
from run import HERE, inputs, load, verify_hashes

SIDES = ("before", "after")


def require(ok, message):
    if not ok:
        raise ValueError(message)


def column_coverage(table):
    """Map every HTML cell to its occupied columns, accounting for both span types."""
    occupied = {}
    coverage = {}
    for row_number, row in enumerate(table.xpath("./tr")):
        column = 0
        for cell in row.xpath("./td|./th"):
            while occupied.get(column, 0) > row_number:
                column += 1
            right = column + int(cell.get("colspan", 1))
            end_row = row_number + int(cell.get("rowspan", 1))
            for position in range(column, right):
                require(occupied.get(position, 0) <= row_number, "Overlapping source cells")
                occupied[position] = end_row
            coverage[cell] = range(column, right)
            column = right
    return coverage


def verify_geometry(document, filing):
    label = document.xpath(filing["row_label"]["xpath"])
    require(len(label) == 1, "Event row missing")
    label = label[0]
    table, = label.xpath("ancestor::table[1]")
    coverage = column_coverage(table)
    rows = {row: index for index, row in enumerate(table.xpath("./tr"))}

    def locate(anchor):
        cell, = document.xpath(anchor["xpath"])
        require(cell in coverage, "Cell outside the source table")
        require(" ".join(cell.text_content().split()) == anchor["text"], "Cell text changed")
        return cell

    locate(filing["row_label"])
    claimed_columns = set()
    for name in ("incurred", "estimated_ultimate", "other_period_incurred"):
        if name not in filing:
            continue
        entry = filing[name]
        cell = locate(entry["value"])
        require(cell.getparent() == label.getparent(), "Value outside event row")
        columns = set(coverage[cell])
        require(claimed_columns.isdisjoint(columns), "Measures reuse a physical column")
        claimed_columns.update(columns)
        for anchor in entry["headers"]:
            header = locate(anchor)
            require(rows[header.getparent()] < rows[cell.getparent()], "Header must precede data")
            require(columns.issubset(coverage[header]), "Header does not span the numeric cell")


def verify_collision(audit, sources, source_anchors, readers, packets, raw):
    collision = audit["column_collision"]
    key = collision["case_id"]
    require("estimated ultimate" in readers[key]["reason"].lower(), "Measure attribution changed")
    for side in SIDES:
        filing = collision[side]
        source = sources[key][side]
        require(filing["accession"] == source["accession"] and filing["url"] == source["url"],
                "Unexpected financial statement")
        event_value, = [a for a in source_anchors[key, side]["support"] if a["role"] == "event value"]
        target = filing["incurred"]["value"]
        alternative = filing["estimated_ultimate"]["value"]
        require(target["xpath"] == event_value["xpath"] and target["text"] == event_value["text"],
                "Incurred-loss column differs from the original reference")
        require(target["xpath"] != alternative["xpath"] and target["text"] == alternative["text"],
                "No numerical collision between the named columns")
        card, = [c for c in packets[key][side]["cards"] if c["card"] == readers[key][side]["card"]]
        for cell in (target, alternative):
            require(cell["xpath"].rsplit("/", 1)[0] == card["xpath"], "Cited row changed")
        if raw is not None:
            from lxml import html
            data = (raw / (source["accession"] + ".htm")).read_bytes()
            require(sha256(data).hexdigest() == source["sha256"], "Unexpected original filing bytes")
            document = html.fromstring(data, parser=html.HTMLParser(encoding="utf-8"))
            verify_geometry(document, filing)


def by_id(rows):
    return {row["id"]: row for row in rows}


def evaluate(raw=None, check=False):
    audit = load(HERE / "packet_test/measure-audit.json")
    verify_hashes(HERE, audit["inputs_sha256"])
    source_rows, references = inputs("new_issuers")
    packets = load(HERE / "packet_test/packets.json")
    readers = load(HERE / "packet_test/assisted.json")
    numerical = score(packets, readers, references)
    answers, refs = by_id(readers), by_id(references)
    cases = by_id(audit["cases"])
    require(len(audit["cases"]) == len(cases) and cases.keys() == refs.keys(), "Incomplete adjudication")
    outcomes = {}
    for scored in numerical["cases"]:
        key = scored["id"]
        case = cases[key]
        require(case["source_definition"] == refs[key]["reason"], "Reference interpretation changed")
        require(case["reader_statement"] == answers[key]["reason"], "Reading attribution changed")
        relation = case["assessed_measure"]
        if scored["claim"] is None:
            require(relation == "no_claim", "Non-numerical reading marked as a claim")
            outcome = scored["outcome"]
        else:
            require(relation in ("same", "different"), "Claim lacks a measure assessment")
            outcome = "wrong_numbers"
            if scored["outcome"] == "exact":
                outcome = "full_match" if relation == "same" else "different_measure"
        if check:
            require(outcome == case["outcome"], "Changed measure classification for " + key)
        outcomes[key] = outcome
    original = load(HERE / "new_issuers/source-audit.json")
    verify_collision(audit, by_id(source_rows), {(s["id"], s["side"]): s for s in original},
                     answers, by_id(packets), raw)
    labels = [r["status"] for r in references]
    counts = list(outcomes.values())
    summary = {
        "eligible_pairs": len(labels) - labels.count("review"),
        "full_measure_matches": counts.count("full_match"),
        "numerical_matches": numerical["counts"]["exact"],
        "different_measure_same_numbers": counts.count("different_measure"),
        "missed_pairs": counts.count("missed"),
        "controls": labels.count("review"),
        "controls_correctly_withheld": counts.count("correctly_withheld"),
    }
    if check:
        require(summary == audit["summary"], "Archived measure summary differs")
    return {"summary": summary, "outcomes": outcomes}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Compare case classifications and totals to the archived audit")
    parser.add_argument("--raw-dir", type=Path, help="Verify actual TD text, spans and headers in both original SEC tables")
    args = parser.parse_args()
    print(json.dumps(evaluate(args.raw_dir, args.check), indent=2))
