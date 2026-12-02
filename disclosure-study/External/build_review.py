"""Refresh the fixed panel embedded inside the standalone review.html."""

import hashlib
import json
from pathlib import Path
import re
from urllib.parse import urlparse


ROOT = Path(__file__).resolve().parent
DATA = re.compile(r'(<script id="review-data" type="application/json">).*?(</script>)', re.DOTALL)


def load(name):
    return json.loads((ROOT / name).read_bytes())


def index_by_id(rows):
    result = {row["id"]: row for row in rows}
    if len(result) != len(rows):
        raise ValueError("Duplicate case identifier")
    return result


def main():
    fingerprint = hashlib.sha256((ROOT / "source-pack.json").read_bytes()).hexdigest()
    source = index_by_id(load("source-pack.json"))
    reference = index_by_id(load("reference.json"))
    method = load("v3_predictions.json")
    model = load("model_predictions.json")
    guard = index_by_id(load("model_guard.json")["by_item"])
    if any(output["input_sha256"] != fingerprint for output in (method, model)):
        raise ValueError("Predictions refer to a different source pack")
    rules_predictions = index_by_id(method["predictions"])
    model_predictions = index_by_id(model["predictions"])
    if any(cases.keys() != source.keys() for cases in (reference, guard, rules_predictions, model_predictions)):
        raise ValueError("Source, reference and output identifiers differ")
    items = []
    for id_, entry in source.items():
        url = urlparse(entry["url"])
        if url.scheme != "https" or url.netloc != "www.sec.gov":
            raise ValueError(f"Expected a direct SEC link for {id_}")
        rules = rules_predictions[id_]
        item = {key: entry[key] for key in ("id", "issuer", "event", "url", "text", "form", "filing_date")}
        item["reference"] = reference[id_]
        item["rules"] = {"record": rules["record"], "spans": [span["text"] for span in rules["source_spans"]]}
        item["model"] = {
            "record": model_predictions[id_]["record"],
            "spans": guard[id_]["source_spans"],
            "accepted": guard[id_]["grounded_accept"],
        }
        items.append(item)
    payload = json.dumps({"panel": fingerprint, "items": items}, ensure_ascii=False, separators=(",", ":"))
    payload = payload.replace("<", r"\u003c").replace("&", r"\u0026")
    review = ROOT / "review.html"
    template = review.read_text(encoding="utf-8")
    filled, substitutions = DATA.subn(lambda match: match[1] + payload + match[2], template)
    if substitutions != 1:
        raise ValueError("Expected one data element in review.html")
    review.write_bytes(filled.encode("utf-8"))


if __name__ == "__main__":
    main()
