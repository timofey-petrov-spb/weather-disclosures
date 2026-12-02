"""Summarize exact automatic records from the three preregistered methods."""

import hashlib
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parent
FIELDS = ("action", "kind", "metric", "lower_usd", "upper_usd")


def load(name):
    return json.loads((ROOT / name).read_bytes())


def summarize(rows):
    automatic = [row for row in rows if row["automatic"]]
    return {
        "excerpts": len(rows),
        "positive_targets": sum(row["positive"] for row in rows),
        "correct_automatic": sum(row["exact"] for row in automatic),
        "incorrect_automatic": sum(not row["exact"] for row in automatic),
        "not_emitted": len(rows) - len(automatic),
    }


def main():
    cases = load("source-pack.json")
    gold = load("reference.json")
    guard = load("model_guard.json")["by_item"]
    source_digest = hashlib.sha256((ROOT / "source-pack.json").read_bytes()).hexdigest()
    methods = {}
    for label, file_name in (("language_model_with_guard", "model_predictions.json"),
                             ("context_v2", "v2_predictions.json"),
                             ("context_v3", "v3_predictions.json")):
        results = load(file_name)
        if results["input_sha256"] != source_digest:
            raise ValueError(f"{label} scored against different source text")
        rows = []
        for case, ref, checked, pred in zip(cases, gold, guard, results["predictions"], strict=True):
            if not case["id"] == ref["id"] == checked["id"] == pred["id"]:
                raise ValueError("ID mismatch")
            record = pred["record"] or {}
            if label == "language_model_with_guard":
                accepted = checked["grounded_accept"]
            else:
                accepted = record.get("action") == "extract" and pred["valid_evidence_and_schema"]
                for span in pred.get("source_spans", []):
                    if case["text"][span["start"]:span["end"]] != span["text"]:
                        raise ValueError(f"Bad evidence offsets {label} {case['id']}")
            exact = accepted and all(record.get(f) == ref[f] for f in FIELDS)
            rows.append({"id": case["id"], "event": case["event"], "positive": ref["action"] == "extract",
                         "automatic": accepted, "exact": exact})
        events = sorted({row["event"] for row in rows})
        methods[label] = {"all": summarize(rows), "by_storm": {
            event: summarize([row for row in rows if row["event"] == event]) for event in events
        }, "items": rows}
    print(json.dumps(methods, indent=2))


if __name__ == "__main__":
    main()
