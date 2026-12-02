"""Compare two independently prepared source judgments on the same passages."""
import argparse
import hashlib
import json
from pathlib import Path


def agreement(panel):
    second = json.loads((panel / "second-review.json").read_bytes())
    if hashlib.sha256((panel / "source-pack.json").read_bytes()).hexdigest() != second["input_sha256"]:
        raise ValueError("Second reader used different input")
    first = json.loads((panel / "reference.json").read_bytes())
    by_id = {r["id"]: r for r in second["items"]}
    if len(by_id) != len(second["items"]) or len(by_id) != len(first) or by_id.keys() != {r["id"] for r in first}:
        raise ValueError("Misaligned source reviews")
    disagreements = {}
    for r in first:
        other = by_id[r["id"]]
        fields = ["status", "basis", "before_usd", "after_usd"]
        differences = [f for f in fields if r[f] != other[f]]
        if differences:
            disagreements[r["id"]] = differences
    return {"pairs": len(first), "matching": len(first) - len(disagreements),
            "differing_fields": disagreements, "readers_using_full_context": [
                i["id"] for i in second["items"] if i.get("requires_full_context")]}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("panel", type=Path)
    print(json.dumps(agreement(parser.parse_args().panel), indent=2))
