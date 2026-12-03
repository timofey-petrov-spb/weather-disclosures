"""Score the dated analyst queue against the separate reference reading."""
import json

from as_of import DESIGN, HERE, load, observations
from evaluate import assess


def score():
    filings = {row["accession"]: row for row in load(HERE / "filings.json")}
    runs = [r for r in observations("2009-03-31T23:59:59Z") if r["decision"] is not None]
    pairs = [{"id": row["decision"]["id"], "issuer": DESIGN["issuers"][row["cik"]], "event": DESIGN["event"],
              "before": filings[row["prior_accession"]], "after": filings[row["accession"]]} for row in runs]
    result = assess(pairs, [row["decision"] for row in runs], load(HERE / "reference.json"))
    return {"filings": len(filings), "pairs": result["pairs"], "counts": result["counts"],
            "review_queue": result["review_queue"],
            "decisions": [{"id": case["id"], "outcome": case["outcome"], "available_utc": row["available_utc"]}
                          for case, row in zip(result["cases"], runs, strict=True)]}


if __name__ == "__main__":
    print(json.dumps(score(), indent=2))
