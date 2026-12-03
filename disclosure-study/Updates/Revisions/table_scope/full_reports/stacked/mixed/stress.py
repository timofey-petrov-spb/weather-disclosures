"""Apply one known semantic change at a time to the two familiar issuers' full original reports."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

from lxml import html

from experiment import HERE, STACKED, choose, load
import amount_columns
import narrative


def replace_once(raw, old, new):
    old, new = old.encode(), new.encode()
    if raw.count(old) != 1:
        raise ValueError(f"Expected one source occurrence of {old!r}")
    return raw.replace(old, new)


def edit_cells(raw, edits):
    tree = html.fromstring(raw, parser=html.HTMLParser(encoding="utf-8"))
    for xpath, before, after in edits:
        node, = tree.xpath(xpath)
        texts = [n for n in node.iter() if n.text and n.text.strip() == before]
        if len(texts) != 1:
            raise ValueError(f"Unexpected original at {xpath}")
        leaf, = texts
        leaf.text = leaf.text.replace(before, after)
    return html.tostring(tree, encoding="utf-8", method="html")


def run(directory):
    manifest = load(STACKED / "unseen/source-pack.json")
    ipc, odyssey = [p for p in manifest if p["id"] in ("NT02", "NT03")]
    audit = {row["side"]: {a["role"]: a["xpath"] for a in row["support"]}
             for row in load(STACKED / "unseen/source-audit.json") if row["id"] == odyssey["id"]}
    checks = []

    def originals(case):
        sides = []
        for key in ("before", "after"):
            source = case[key]
            raw = (directory / (source["accession"] + ".htm")).read_bytes()
            if sha256(raw).hexdigest() != source["sha256"]:
                raise ValueError("Original differs")
            sides.append(raw)
        return sides

    def check(name, case, raw, locate, expected):
        before, after = [locate(data, case["event"], case[side]) for data, side in zip(raw, ("before", "after"))]
        decision = choose(case, before, after)
        observed = [decision[k] for k in ("basis", "before_usd", "after_usd", "delta_usd")]
        target = [None] * 4 if expected is None else ["net", *expected, expected[1] - expected[0]]
        correct_status = ("review" if expected is None else "repeated" if expected[0] == expected[1] else "revised")
        checks.append({"check": name, "pass": observed == target and decision["status"] == correct_status,
                       "expected": target, "observed": observed, "status": decision["status"]})

    a, b = originals(ipc)
    ipc_gold = (106000000, 160000000)
    check("IPC paragraph channel on originals", ipc, [a, b], narrative.locate, ipc_gold)
    for name, old, new, pair in (
        ("Change only Gustav's neighboring loss", "$3.7 million from hurricane Gustav", "$97.4 million from hurricane Gustav", ipc_gold),
        ("Change only the quarterly Ike estimate", "$106.0 million from hurricane Ike", "$109.5 million from hurricane Ike", (109500000, 160000000)),
        ("Move the quarterly amount to Gustav", "$106.0 million from hurricane Ike", "$106.0 million from hurricane Gustav", None),
        ("Pool the quarterly estimate across storms", "$106.0 million from hurricane Ike", "$106.0 million from hurricanes Ike and Gustav", None)):
        check(name, ipc, [replace_once(a, old, new), b], narrative.locate, pair)
    claim = "net amount recorded for hurricane Ike was $160 million"
    for name, replacement, pair in (
        ("Flat annual estimate", "net amount recorded for hurricane Ike was $106 million", (106000000, 106000000)),
        ("Declining annual estimate", "net amount recorded for hurricane Ike was $90 million", (106000000, 90000000)),
        ("Gross annual value against net interim", "gross amount recorded for hurricane Ike was $160 million", None),
        ("Annual value is explicitly in Canadian dollars", "net amount recorded for hurricane Ike was CAD 160 million", None)):
        check(name, ipc, [a, replace_once(b, claim, replacement)], narrative.locate, pair)

    a, b = originals(odyssey)
    gold = (123200000, 143800000)
    check("Odyssey grouped table channel on originals", odyssey, [a, b], amount_columns.locate, gold)
    check("Parsing and reserializing both full reports", odyssey, [edit_cells(a, []), edit_cells(b, [])],
          amount_columns.locate, gold)
    ann = audit["after"]
    dollar_cell = ann["event value"]
    row = dollar_cell.rsplit("/", 1)[0]
    for name, edits, pair in (
        ("Raise adjacent percentage with dollars unchanged", [(row + "/td[40]", "7.0", "43.1")], gold),
        ("Two percentage values in the group header", [(ann["USD column"], "$", "NPE")], None),
        ("Total dollars disagree with the four components", [(dollar_cell, "143.8", "511.0")], None),
        ("Swap consolidated dollars and percentage", [(dollar_cell, "143.8", "7.0"), (row + "/td[40]", "7.0", "143.8")], None)):
        check(name, odyssey, [a, edit_cells(b, edits)], amount_columns.locate, pair)
    return {"n": len(checks), "passed": sum(c["pass"] for c in checks), "checks": checks}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw-dir", type=Path, required=True)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    result = run(args.raw_dir)
    if args.check and result != load(HERE / "stress-results.json"):
        raise SystemExit("Stress outcomes differ from archive")
    print(json.dumps(result, indent=2))
