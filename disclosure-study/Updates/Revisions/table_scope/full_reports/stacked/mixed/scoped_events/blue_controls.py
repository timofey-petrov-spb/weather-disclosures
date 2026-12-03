"""Change one Blue Capital annual field at a time in the full primary document."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
from lxml import html

from run import MIXED, inputs, load
import tables
from compare import choose


def run(directory):
    pair, = [p for p in inputs("blue_james")[0] if p["id"] == "MX01"]
    audit = {r["side"]: {i["role"]: i for i in r["support"]}
             for r in load(MIXED / "transfer/source-audit.json") if r["id"] == pair["id"]}
    originals = {}
    for side in ("before","after"):
        meta = pair[side]
        originals[side] = (directory / (meta["accession"] + ".htm")).read_bytes()
        if sha256(originals[side]).hexdigest() != meta["sha256"]:
            raise ValueError("Changed original")
    trials = [
        ("original", None, "", "", 36600000),
        ("adjust current Irma cell", "event value", "36.6", "31.6", 31600000),
        ("replace adjacent Matthew amount", "prior-year value", "3.3", "91.3", 36600000),
        ("replace current event name", "event", "Irma", "Julia", None),
        ("annual column reports previous year", "period", "2017", "2015", None),
        ("different retrocession agreement", "net basis", "BW Retrocessional Agreement", "Other Retrocessional Agreement", None),
        ("foreign currency", "units", "U.S.", "Canadian", None)]
    early = tables.locate(originals["before"], pair["event"], pair["before"])
    results = []
    for name, role, old, new, expected in trials:
        raw = originals["after"]
        if role:
            doc = html.fromstring(raw, parser=html.HTMLParser(encoding="utf-8"))
            node, = doc.xpath(audit["after"][role]["xpath"])
            leaf, = [n for n in node.iter() if n.text and old in n.text]
            leaf.text = leaf.text.replace(old, new)
            raw = html.tostring(doc, method="html",encoding="utf-8")
        late = tables.locate(raw,pair["event"],pair["after"])
        actual = choose(pair,early,late)
        if actual["after_usd"] != expected or actual["delta_usd"] != (expected - 35700000 if expected is not None else None):
            raise ValueError(f"{name}: {actual['after_usd']} instead of {expected}")
        results.append({"trial":name,"status":actual["status"],"after_usd":actual["after_usd"],"delta_usd":actual["delta_usd"]})
    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw-dir",type=Path,required=True)
    print(json.dumps(run(parser.parse_args().raw_dir),indent=2))
