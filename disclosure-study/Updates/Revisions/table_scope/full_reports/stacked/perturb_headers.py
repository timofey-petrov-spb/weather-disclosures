"""Replay labelled counterfactual edits on two previously opened SEC report pairs."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import sys

from lxml import etree, html

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from compare import choose
from perturb import checked_bytes


ROOT_NODE = "/html/body/document/type/sequence/filename/description/text"
UNITED = "/div[19]/div[2]/table"
QUARTER = "/div[48]/div[2]/table"
YTD = "/div[69]/div[2]/table"
BUSINESSES = "/div[93]/table[2]"
LINES = "/div[95]/table[2]"


def cell(table, row, column):
    return f"{table}/tr[{row}]/td[{column}]"


def edit(raw, changes):
    doc = html.fromstring(raw, parser=html.HTMLParser(encoding="utf-8"))
    for path, old, new in changes:
        element, = doc.xpath(ROOT_NODE + path)
        node, = [v for v in element.xpath(".//text()") if old in v]
        if node.count(old) != 1:
            raise ValueError(f"Edit is ambiguous at {path}: {old!r}")
        owner = node.getparent()
        if node.is_text:
            owner.text = node.replace(old, new)
        elif node.is_tail:
            owner.tail = node.replace(old, new)
        else:
            raise ValueError(f"Unsupported text at {path}")
    return etree.tostring(doc, method="html", encoding="utf-8")


def changed_both_interim(row, col, old, new):
    return [(cell(table, row, col), old, new) for table in (QUARTER, YTD)]


# The assertions use the manual cell and scope checks in ../new_insurers/source-proof.json.
# Coordinates occur only in this test fixture and are never passed to the locator.
def cases():
    united = (15_750_000, 178_193_000, "2005-07-01")
    validus = (183_372_000, 260_567_000, "2008-01-01")
    yield "United Fire: original pair", "NF01", None, None, united
    yield "United Fire: parse and serialize both documents without an edit", "NF01", [], [], united
    yield "United Fire: change only the annual loss cell", "NF01", None, [
        (cell(UNITED, 7, 4), "178,193", "173,019")], (15_750_000, 173_019_000, "2005-07-01")
    yield "United Fire: change neighboring EPS and combined ratio", "NF01", None, [
        (cell(UNITED, 7, 8), "(5.16", "(9.27"), (cell(UNITED, 7, 12), "39.1", "48.9")], united
    yield "United Fire: change only the annual unit from thousands to millions", "NF01", None, [
        ("/div[19]/div[1]", "Thousands", "Millions")], (15_750_000, 178_193_000_000, "2005-07-01")
    yield "United Fire: substitute euros for dollars in the annual table", "NF01", None, [
        ("/div[19]/div[1]", "Dollars In Thousands", "Euros In Thousands")], None
    yield "United Fire: change the annual basis from net to gross", "NF01", None, [
        (cell(UNITED, 5, 3), "Net of Reinsurance", "Gross of Reinsurance")], None
    yield "United Fire: replace the complete stacked loss header with a premium header", "NF01", None, [
        (cell(UNITED, 3, 3), "Losses and Loss", "Reinstatement"), (cell(UNITED, 4, 3), "Settlement Expenses,", "Premiums,")], None
    yield "United Fire: change net losses into a mixed loss-and-premium measure", "NF01", None, [
        (cell(UNITED, 5, 3), "Net of Reinsurance", "Net of Reinsurance, plus Reinstatement Premiums")], None
    yield "United Fire: label the annual row as an aggregate of two storms", "NF01", None, [
        (cell(UNITED, 7, 1), "Hurricane Katrina", "Hurricane Katrina and Hurricane Rita")], None
    yield "United Fire: explicitly date the annual table one year earlier", "NF01", None, [
        ("/div[18]/div[9]", "year. Included", "year ended December 31, 2004. Included")], None
    yield "Validus: original pair", "NF02", None, None, validus
    yield "Validus: parse and serialize both documents without an edit", "NF02", [], [], validus
    yield "Validus: change only the quarter loss, leaving the nine-month loss intact", "NF02", [
        (cell(QUARTER, 26, 4), "183,372", "148,993")], None, validus
    # The nine-month table has no local printed scale. Its dated introduction gives
    # ordered, rounded storm amounts. A discrepant cell loses this independent anchor.
    yield "Validus: break the nine-month cell's agreement with the rounded caption", "NF02", [
        (cell(YTD, 26, 4), "183,372", "188,193")], None, (183_372_000, 260_567_000, "2008-07-01")
    yield "Validus: change the nine-month exact amount within the same rounding interval", "NF02", [
        (cell(YTD, 26, 4), "183,372", "183,406")], None, (183_406_000, 260_567_000, "2008-01-01")
    yield "Validus: change the nine-month cell and its independent rounded amount together", "NF02", [
        (cell(YTD, 26, 4), "183,372", "188,193"),
        ("/div[69]/div[1]", "183.4", "188.2")], None, (188_193_000, 260_567_000, "2008-01-01")
    yield "Validus: swap storm order in the nine-month caption only", "NF02", [
        ("/div[69]/div[1]", "Ike and Gustav", "Gustav and Ike")], None, (183_372_000, 260_567_000, "2008-07-01")
    yield "Validus: change the adjacent premium and income in both interim periods", "NF02", (
        changed_both_interim(26, 8, "(18,357", "(79,301") + changed_both_interim(26, 12, "165,015", "104,071")), None, validus
    yield "Validus: change subsidiary-only losses and the consolidated ratio", "NF02", None, [
        (cell(BUSINESSES, 10, 6), "216,127", "215,127"), (cell(BUSINESSES, 10, 14), "44,440", "45,440"),
        (cell(BUSINESSES, 10, 26), "20.7", "25.1")], validus
    yield "Validus: change both annual consolidated losses and their rounded caption together", "NF02", None, [
        (cell(BUSINESSES, 10, 22), "260,567", "272,152"), (cell(LINES, 21, 4), "260,567", "272,152"),
        ("/div[95]/div[3]", "260.6", "272.2")], (
        183_372_000, 272_152_000, "2008-01-01")
    yield "Validus: introduce a contradiction between the two annual consolidated amounts", "NF02", None, [
        (cell(BUSINESSES, 10, 22), "260,567", "272,152")], None
    yield "Validus: replace the consolidated section heading with a subsidiary in both interim periods", "NF02", (
        changed_both_interim(21, 1, "Total", "Talbot")), None, None
    yield "Validus: switch the consolidated section to Gustav in both interim periods", "NF02", (
        changed_both_interim(21, 1, "Hurricane Ike", "Hurricane Gustav")), None, None
    yield "Validus: label the interim consolidated row as a single line of business", "NF02", (
        changed_both_interim(26, 1, "All lines", "Property")), None, None
    yield "Validus: change the nine-month period to the prior year and change its amount", "NF02", [
        ("/div[69]/div[1]", "2008", "2007"), (cell(YTD, 26, 4), "183,372", "188,193")], None, (
        183_372_000, 260_567_000, "2008-07-01")


def snapshot(before, after, before_start, metadata):
    return dict(status="revised" if before != after else "repeated", basis="net",
                before_usd=before, after_usd=after, delta_usd=after - before,
                before_start=before_start, before_end=metadata["before"]["report_date"],
                after_start=metadata["after"]["report_date"][:4] + "-01-01", after_end=metadata["after"]["report_date"])


def run(directory):
    from headings import locate

    pack = json.loads((HERE.parent / "new_insurers/source-pack.json").read_text(encoding="utf-8"))
    pairs = {p["id"]: p for p in pack if p["id"] in {"NF01", "NF02"}}
    original = {(pid, side): checked_bytes(p[side], directory) for pid, p in pairs.items() for side in ("before", "after")}
    previous = {}
    results = []
    for name, pid, before_edit, after_edit, target in cases():
        p = pairs[pid]
        rows = []
        for side, changes in (("before", before_edit), ("after", after_edit)):
            raw = original[pid, side]
            if changes is not None:
                raw = edit(raw, changes)
            fingerprint = sha256(raw).hexdigest()
            key = (pid, side, fingerprint)
            if key not in previous:
                previous[key] = locate(raw, p["event"], p[side])
            rows.append(previous[key])
        selected = choose(p, *rows)
        seen = {k: selected[k] for k in ("status", "basis", "before_usd", "after_usd", "delta_usd")}
        for side in ("before", "after"):
            for boundary in ("start", "end"):
                seen[f"{side}_{boundary}"] = (selected[side] or {}).get("period_" + boundary)
        expected = snapshot(*target, p) if target else {k: "review" if k == "status" else None for k in seen}
        results.append(dict(case=name, pair_id=pid, expected=expected, observed=seen, passed=expected == seen))
    return {"panel": "previously inspected development reports; controlled edits, not independent observations",
            "source_sha256": {p[side]["accession"]: p[side]["sha256"] for p in pairs.values() for side in ("before", "after")},
            "total": len(results), "passed": sum(v["passed"] for v in results), "results": results}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw-dir", type=Path, required=True)
    options = parser.add_mutually_exclusive_group()
    options.add_argument("--write", action="store_true", help="Archive the full result, including failures")
    options.add_argument("--check", action="store_true", help="Check all observations against the archived run")
    args = parser.parse_args()
    report = run(args.raw_dir)
    artifact = HERE / "controls.json"
    if args.check and json.loads(artifact.read_text(encoding="utf-8")) != report:
        raise SystemExit("Results differ from the archived controls.")
    if args.write:
        artifact.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"{report['passed']}/{report['total']} controls passed.")
    for trial in report["results"]:
        if not trial["passed"]:
            print(trial["case"], {k: [v, trial["observed"][k]] for k, v in trial["expected"].items() if v != trial["observed"][k]})
