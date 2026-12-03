"""Check source citations in a packet reader's response without access to any reference labels."""
import argparse
import json
from pathlib import Path

from review_score import endpoint
from run import load


def audit(packets, answers):
    if not isinstance(answers,list) or len(answers) != len(packets):
        raise ValueError("Supply one decision per packet")
    by_id = {answer["id"]: answer for answer in answers}
    if set(by_id) != {p["id"] for p in packets}:
        raise ValueError("Missing or repeated decision")
    result = []
    for packet in packets:
        a = by_id[packet["id"]]
        record = {"id":a["id"],"issuer":packet["issuer"],"event":packet["event"],"reason":a["reason"]}
        if a["status"] == "review":
            if a["before"] is not None or a["after"] is not None:
                raise ValueError("Unresolved case contains amounts")
            result.append({**record,"status":"review"})
            continue
        first, last = (endpoint(a[side],packet[side]) for side in ("before","after"))
        status = "repeated" if first == last else "revised"
        if status != a["status"] or a["before"]["basis"] != a["after"]["basis"]:
            raise ValueError("Incompatible basis or inconsistent change status")
        output = {**record,"status":status,"basis":a["before"]["basis"],"before_usd":first,"after_usd":last,"delta_usd":last-first}
        for side in ("before","after"):
            val = a[side]
            card, = [c for c in packet[side]["cards"] if c["card"] == val["card"]]
            output[side] = {"accession":packet[side]["accession"],"card":val["card"],"card_xpath":card["xpath"],"quote":val["quote"]}
        result.append(output)
    return result


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("packets",type=Path)
    p.add_argument("answers",type=Path)
    args = p.parse_args()
    print(json.dumps(audit(load(args.packets),load(args.answers)),indent=2))
