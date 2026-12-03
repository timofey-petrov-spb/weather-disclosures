"""Locate the first missing evidence in the frozen net-note branch, by filing."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

from lxml import html

from predict import prior
import incurred
import reserve


def inspect(case, side, directory, recorded, cards):
    meta = case[side]
    data = (directory / (meta["accession"] + ".htm")).read_bytes()
    if sha256(data).hexdigest() != meta["sha256"]:
        raise ValueError("Original SEC bytes differ")
    doc = html.fromstring(data, parser=html.HTMLParser(encoding="utf-8"))
    tagged = bool(doc.xpath("//*[name()='ix:nonfraction'][1]"))
    contexts, units = reserve.contexts(doc, meta)
    bridge = bool(contexts and units and reserve.note_evidence(doc, meta))
    has_observation = bool(recorded["net_note"])
    if has_observation:
        note_result = "named event tied to independently reconciled net total"
    elif not tagged:
        note_result = "no inline numeric XBRL facts"
    elif not contexts or not units:
        note_result = "no eligible consolidated duration context or USD unit"
    elif not bridge:
        note_result = "could not reconcile the recognized statement and note layouts"
    else:
        note_result = "note reconciled; single storm not linked through the operating table and text"
    tables = [t for t in doc.xpath("//table[not(.//table)]") if not incurred.tables.hidden(t)
              and case["event"].casefold() in " ".join(t.itertext()).casefold()]
    return {"id": case["id"], "side": side, "accession": meta["accession"], "note_result": note_result,
            "visible_leaf_tables_naming_event": len(tables),
            "incurred_column_candidates": len(recorded["incurred_column"]),
            "net_note_candidates": len(recorded["net_note"]),
            "all_channel_candidates": sum(map(len, recorded.values())),
            "offered_model_amounts": sum(len(card["choices"]) for card in cards) if cards is not None else None}


def analyze(folder, directory):
    manifest = prior.load(folder / "source-pack.json")
    archive = prior.load(folder / "predictions.json")["filings"]
    packet_path = folder / "packets.json"
    packets = {p["id"]: p for p in prior.load(packet_path)} if packet_path.exists() else {}
    return [inspect(case, side, directory, archive[case["id"]][side],
                    packets[case["id"]][side]["cards"] if packets else None)
            for case in manifest for side in ("before", "after")]


def narrative_access(folder, directory):
    # This additional diagnostic applies to a panel whose primary dollar anchors are
    # all in HTML text blocks, including text footnotes outside the source table.
    packets = {p["id"]: p for p in prior.load(folder / "packets.json")}
    rows = []
    for audit in prior.load(folder / "source-audit.json"):
        targets = [a for a in audit["support"] if a["role"] == "event value"]
        if not targets:
            continue
        target, = targets
        packet = packets[audit["id"]][audit["side"]]
        data = (directory / (packet["accession"] + ".htm")).read_bytes()
        if sha256(data).hexdigest() != packet["sha256"]:
            raise ValueError("Wrong document in access diagnostic")
        doc = html.fromstring(data, parser=html.HTMLParser(encoding="utf-8"))
        node, = doc.xpath(target["xpath"])
        full = " ".join(node.text_content().split())
        start, stop = target["start"], target["stop"]
        if full[start:stop] != target["text"]:
            raise ValueError("Source passage at annotated offset differs")
        shown, eligible = [], []
        for card in packet["cards"]:
            if card["kind"] != "text" or card["xpath"] != target["xpath"]:
                continue
            body = card["body"]
            if full.count(body) != 1:
                continue
            offset = full.index(body)
            if not (offset <= start and stop <= offset + len(body)):
                continue
            shown.append(card["card"])
            for choice in card["choices"]:
                pos = offset + choice["offset_in_excerpt"]
                if start <= pos and pos + len(choice["text"]) <= stop:
                    eligible.append(choice["id"])
        rows.append({"id": audit["id"], "side": audit["side"], "accession": packet["accession"],
                     "source_target": target, "cards_showing_target": shown, "eligible_money_choices": eligible})
    return {"positive_filing_dates": len(rows),
            "seen_at_annotated_position": sum(bool(r["cards_showing_target"]) for r in rows),
            "offered_at_annotated_position": sum(bool(r["eligible_money_choices"]) for r in rows), "filings": rows}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--raw-dir", type=Path, required=True)
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--access", action="store_true", help="Audit anchored narrative dollar mentions in source packets")
    args = parser.parse_args()
    result = narrative_access(args.folder, args.raw_dir) if args.access else analyze(args.folder, args.raw_dir)
    archive = "access.json" if args.access else "diagnostics.json"
    if args.check and result != prior.load(args.folder / archive):
        raise SystemExit("Filing diagnostics differ")
    print(json.dumps(result, indent=2))
