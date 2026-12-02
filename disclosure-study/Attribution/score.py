"""Score the separately frozen proposals and audit effects on known extraction runs."""

import argparse
import hashlib
import json
from pathlib import Path

from check import check, extract, verify
from pilot import FIELDS


PILOT = Path(__file__).resolve().parents[1]
UNASSESSED = {"no_monetary_candidate", "no_local_target_anchor", "no_matching_printed_amount"}


def load(path):
    raw = path.read_bytes()
    return json.loads(raw), hashlib.sha256(raw).hexdigest()


def indexed(rows):
    index = {row["id"]: row for row in rows}
    if len(index) != len(rows):
        raise ValueError("Duplicate case identifier")
    return index


def aligned(reference_ids, rows):
    index = indexed(rows)
    if index.keys() != reference_ids:
        raise ValueError("Case identifiers do not agree")
    return index


def predictions(path, source_hash, cases):
    data, _ = load(path)
    if data["input_sha256"] != source_hash:
        raise ValueError(f"{path.name} prediction source hash mismatch")
    return aligned(cases.keys(), data["predictions"])


def holdout(source, reference, output):
    sources, source_hash = load(source)
    cases = indexed(sources)
    refs, reference_hash = load(reference)
    gold = aligned(cases.keys(), refs)
    results = predictions(output, source_hash, cases)
    rows = []
    for id_, case in cases.items():
        prediction = results[id_]
        reference = gold[id_]
        supported, flagged = reference["supported"], prediction["needs_review"]
        if type(supported) is not bool or type(flagged) is not bool:
            raise ValueError(f"Expected boolean reference and prediction at {id_}")
        for span in prediction["source_spans"]:
            if case["text"][span["start"]:span["end"]] != span["text"]:
                raise ValueError(f"Source span mismatch at {id_}")
        rows.append({"id": id_, "event": case["event"], "supported": supported, "needs_review": flagged,
                     "reason": prediction["reason"], "reference_rationale": reference["rationale"]})

    supported = [row for row in rows if row["supported"]]
    unsupported = [row for row in rows if not row["supported"]]
    caught = [row["id"] for row in unsupported if row["needs_review"]]
    missed = [row["id"] for row in unsupported if not row["needs_review"]]
    false_flags = [row["id"] for row in supported if row["needs_review"]]
    retained = [row["id"] for row in supported if not row["needs_review"]]
    scoped = [row["id"] for row in rows if row["reason"] not in UNASSESSED]
    return {"source_sha256": source_hash, "reference_sha256": reference_hash,
            "counts": {"cases": len(rows), "supported": len(supported), "unsupported": len(unsupported),
                       "unsupported_flagged": len(caught), "unsupported_unflagged": len(missed),
                       "supported_flagged": len(false_flags), "supported_unflagged": len(retained),
                       "local_anchor_and_amount_matched": len(scoped)},
            "ids": {"unsupported_flagged": caught, "unsupported_unflagged": missed,
                    "supported_flagged": false_flags, "supported_unflagged": retained,
                    "local_anchor_and_amount_matched": scoped},
            "by_item": rows,
            "interpretation": "Unflagged means no local joint-cause objection. It is not a validated claim."}


def is_extraction(record):
    return isinstance(record, dict) and record.get("action") == "extract"


def audit(cases, gold, entries):
    rows = []
    for id_, case in cases.items():
        record, accepted = entries[id_]
        exact = is_extraction(record) and all(record.get(key) == gold[id_][key] for key in FIELDS)
        flag, reason, _ = check(case, record)
        if accepted or flag:
            rows.append({"id": id_, "accepted_before": accepted, "exact": exact,
                         "flagged_by_attribution": flag, "reason": reason})
    before = [row for row in rows if row["accepted_before"]]
    after = [row for row in before if not row["flagged_by_attribution"]]

    def counts(records):
        return {"accepted": len(records), "exact": sum(row["exact"] for row in records),
                "incorrect": sum(not row["exact"] for row in records)}

    return {"before": counts(before), "after": counts(after),
            "accepted_removed": [row["id"] for row in before if row["flagged_by_attribution"]],
            "useful_accepted_removed": [row["id"] for row in before if row["exact"] and row["flagged_by_attribution"]],
            "useful_raw_candidates_flagged": [row["id"] for row in rows if row["exact"] and row["flagged_by_attribution"]],
            "by_item": rows}


def replay():
    result = {}
    for name in ("Helene", "Beryl", "Irma", "Harvey", "External"):
        directory = PILOT if name == "Helene" else PILOT / name
        rows, fingerprint = load(directory / "source-pack.json")
        cases = indexed(rows)
        gold = aligned(cases.keys(), load(directory / "reference.json")[0])
        qb = predictions(directory / "model_predictions.json", fingerprint, cases)
        rules = {}
        qwen = {}
        if name == "External":
            historical = predictions(directory / "v3_predictions.json", fingerprint, cases)
            guard = aligned(cases.keys(), load(directory / "model_guard.json")[0]["by_item"])
        for id_, case in cases.items():
            model_record = qb[id_]["record"]
            model_accepted = is_extraction(model_record) and verify(case, model_record)[0]
            if name == "External":
                rule_record = historical[id_]["record"]
                rule_accepted = is_extraction(rule_record) and historical[id_]["valid_evidence_and_schema"]
                if guard[id_]["grounded_accept"] != model_accepted:
                    raise ValueError(f"Historical model guard mismatch at {id_}")
            else:
                rule_record, _, _ = extract(case)
                rule_accepted = is_extraction(rule_record)
            qwen[id_] = (model_record, model_accepted)
            rules[id_] = (rule_record, rule_accepted)
        result[name] = {"source_sha256": fingerprint, "case_count": len(cases),
                        "rules_source": "archived V3 predictions" if name == "External" else "frozen V3 replay",
                        "contextual_rules_v3": audit(cases, gold, rules),
                        "qwen_with_existing_evidence_check": audit(cases, gold, qwen)}
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    subcommands = parser.add_subparsers(dest="command", required=True)
    trial = subcommands.add_parser("holdout")
    for name in ("source", "reference", "predictions", "output"):
        trial.add_argument(name, type=Path)
    subcommands.add_parser("replay").add_argument("output", type=Path)
    args = parser.parse_args()
    result = holdout(args.source, args.reference, args.predictions) if args.command == "holdout" else replay()
    args.output.write_bytes((json.dumps(result, indent=2, ensure_ascii=False) + "\n").encode())


if __name__ == "__main__":
    main()
