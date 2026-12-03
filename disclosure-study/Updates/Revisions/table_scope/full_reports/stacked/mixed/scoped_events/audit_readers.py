"""Recalculate the separate evidence-packet results from archived, label-blind decisions."""
import argparse
import json

from review_score import score
from run import HERE, inputs, load, verify_hashes


def evaluate():
    folder = HERE / "packet_test"
    verify_hashes(HERE, load(HERE / "freeze.json")["sha256"])
    verify_hashes(folder, load(folder / "decision-seal.json")["sha256"])
    manifest, reference = inputs("new_issuers")
    packets = load(folder / "packets.json")
    if [p["id"] for p in packets] != [p["id"] for p in manifest]:
        raise ValueError("Packets differ from the enrolled roster")
    for p, case in zip(packets,manifest,strict=True):
        if p["issuer"] != case["issuer"] or p["event"] != case["event"]:
            raise ValueError("Wrong packet event or issuer")
        for side in ("before","after"):
            if p[side]["accession"] != case[side]["accession"] or len(p[side]["cards"]) > 8:
                raise ValueError("Different source accession or passage budget")
    auto = load(folder / "automatic-decisions.json")
    official = load(HERE / "new_issuers-run.json")["policies"]["new"]["cases"]
    for row, frozen in zip(official,auto,strict=True):
        if row["id"] != frozen["id"] or any(row["decision"][k] != v for k,v in frozen.items() if k != "id"):
            raise ValueError("Automatic result changed after opening the references")
    local = [r["decision"] for r in load(folder / "local-replies.json")["readings"]]
    return {"local_proposal_with_quote_check":score(packets,local,reference),
            "assisted_packet_reading":score(packets,load(folder / "assisted.json"),reference)}


def packet_access():
    packets = load(HERE / "packet_test/packets.json")
    anchors = load(HERE / "new_issuers/retrieval-anchors.json")
    by_id = {p["id"]: p for p in packets}
    ranks = []
    for row in anchors:
        document = by_id[row["id"]][row["side"]]
        if document["accession"] != row["accession"]:
            raise ValueError("Access check points to the wrong filing")
        hits = [card["card"] for card in document["cards"] if any(
            card["xpath"] == t["unit_xpath"] and t["needle"] in card["body"]
            for t in row["targets"]
        )]
        ranks.append({"id": row["id"], "side": row["side"], "accession": row["accession"],
                      "first_card": min(hits, default=None)})
    cards = sum(len(p[side]["cards"]) for p in packets for side in ("before", "after"))
    return {"total_cards": cards, "positive_filing_dates": len(ranks),
            "definition": "First card containing the annotated dollar string in the original paragraph "
                          "or table row. A row can contain several identically valued cells. The count "
                          "measures access to a source location, not the identity of the financial measure.",
            "hit_counts_within_shown_order": {
                str(k): sum(row["first_card"] is not None and row["first_card"] <= k for row in ranks)
                for k in (1, 3, 5, 8)
            }, "filings": ranks}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--access", action="store_true", help="Audit source access in the presented card order")
    args = parser.parse_args()
    result = packet_access() if args.access else evaluate()
    archive = "packet_test/access.json" if args.access else "packet_test/results.json"
    if args.check and result != load(HERE / archive):
        raise SystemExit("Packet-only results differ")
    print(json.dumps(result,indent=2))
