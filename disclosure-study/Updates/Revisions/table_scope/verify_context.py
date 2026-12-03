"""Verify additional analyst-selected contexts in the two original Cincinnati filings."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parent
OLD = ROOT.parent / "scoped/holdout"
sys.path.insert(0, str(OLD))
import verify_sources


def verify(archive):
    from lxml import html
    sources = json.loads((OLD / "source-pack.json").read_bytes())
    sides = {side["accession"]: side for pair in sources for side in (pair["before"], pair["after"])}
    proofs = {p["document"]["accession"]: (key, p) for key, p in
              json.loads((OLD / "source-proof.json").read_bytes()).items()}
    cached = {}
    checked = []
    for extra in json.loads((ROOT / "context-supplement.json").read_bytes()):
        acc = extra["accession"]
        key, proof = proofs[acc]
        if acc not in cached:
            data = verify_sources.archived_file(archive, key, proof["document"]).read_bytes()
            if hashlib.sha256(data).hexdigest() != proof["document"]["raw_html_sha256"]:
                raise ValueError(f"Original HTML fingerprint differs for {acc}")
            cached[acc] = html.fromstring(data, parser=html.HTMLParser(encoding="utf-8"))
            verify_sources.verify_table(cached[acc], proof, sides[acc])
        doc = cached[acc]
        pointer = verify_sources.one(doc, extra["xpath"])
        quote = verify_sources.text(pointer)
        if quote.count(extra["text"]) != 1:
            raise ValueError(f"Supplement quote is missing or ambiguous: {extra}")
        table = verify_sources.one(doc, proof["table_xpath"])
        cell = verify_sources.one(doc, proof["anchors"]["amount_cell"])
        if extra["field"] == "year_context":
            prior_year_rows = (row for row in cell.getparent().itersiblings(preceding=True)
                               if re.fullmatch(r"\d{4}", verify_sources.text(row)))
            if pointer.getparent() is not next(prior_year_rows, None) or table not in pointer.iterancestors():
                raise ValueError(f"Year does not govern the selected event row: {acc}")
        else:
            previous = list(table.getparent().itersiblings(preceding=True))
            if pointer not in previous or (extra["field"] == "period_definition"
                                           and (previous.index(pointer) > 3 or "following table" not in quote.lower())):
                raise ValueError(f"Source context does not precede the selected table: {acc}")
            if extra["field"] == "entity_scope_context" and quote != extra["text"]:
                raise ValueError("Selected section heading does not match in full")
        checked.append({"accession": acc, "field": extra["field"], "quote": extra["text"],
                        "xpath": extra["xpath"], "source": proof["document"]["url"]})
    return checked


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", required=True, type=Path)
    args = parser.parse_args()
    print(json.dumps(verify(args.archive), indent=2))
