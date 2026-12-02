"""Rebuild the Ian SEC timeline from source reviews and recorded replays."""

from datetime import datetime
import json
from pathlib import Path
from urllib.parse import urlsplit
from zipfile import ZipFile, ZipInfo


HERE = Path(__file__).resolve().parent
UPDATES = HERE.parent
NAMES = {"HCI": "HCI Group", "UVE": "Universal Insurance Holdings"}
TICKERS = {"0001400810": "HCI", "0000891166": "UVE"}
STATUS_LABELS = {
    "first_in_corpus": "First periodic example",
    "repeated_prior": "Repeated estimate",
    "revised_prior": "Revised estimate",
    "new_information": "New information",
}
EARLY_METRICS = {
    "gross_ultimate_loss": "Gross ultimate loss estimate",
    "retained_loss": "Retained Hurricane Ian losses",
    "retrospective_reinsurance_benefit_reduction": "Reduction in retrospective reinsurance benefits",
}
NOTES = {
    "0000891166-22-000114": (
        "The first periodic Universal filing repeats its rounded estimate of about USD 1 billion in "
        "gross ultimate losses. The earlier October 11 exhibit reported the same rounded gross figure."
    )
}


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def base(source, ticker, url, index, form):
    accepted = datetime.fromisoformat(source["accepted_at_utc"].replace("Z", "+00:00"))
    if accepted.utcoffset() is None:
        raise ValueError(f"Missing UTC offset for {source['accession']}")
    return {
        "accession": source["accession"],
        "ticker": ticker,
        "issuer": NAMES[ticker],
        "accepted": round(accepted.timestamp() * 1000),
        "accepted_at_utc": source["accepted_at_utc"],
        "url": url,
        "index": index,
        "form": form,
    }


def periodic_rows():
    manifest = {row["accession"]: row for row in load(UPDATES / "manifest.json")}
    retrieved = {row["accession"]: row for row in load(UPDATES / "timeline.json")}
    for row in load(UPDATES / "reference.json"):
        accession = row["accession"]
        metadata = manifest[accession]
        if (row["accepted_at_utc"] != metadata["accepted_at_utc"] or
                row["url"] != metadata["url"] or row["form"] != metadata["form"]):
            raise ValueError(f"Periodic review contradicts its SEC manifest: {accession}")
        yield {
            **base(row, TICKERS[metadata["cik"]], row["url"], metadata["index_url"], row["form"]),
            "period": row["period_end"], "metric": row["metric"],
            "amount": row["amount_usd"], "qualifier": row["amount_qualifier"],
            "status": row["status"], "prior": row["prior_accession"],
            "label": STATUS_LABELS[row["status"]],
            "note": NOTES.get(accession, row["rationale"]), "quote": row["quote"],
            "section": row["section"], "matches": len(retrieved[accession]["matches"]),
        }


def early_rows():
    hits = {row["accession"]: row for row in load(UPDATES / "release-hits.json")}
    for row in load(UPDATES / "Early/source-review.json")["filings"]:
        hit = hits.pop(row["accession"])
        selected = [source for source in row["exhibits"] if source.get("financial_measure")]
        if len(selected) != 1:
            raise ValueError(f"Expected one sourced example from the exhibit: {row['accession']}")
        exhibit = selected[0]
        measure = exhibit["financial_measure"]
        counts = {source["url"]: len(source["blocks"]) for source in hit["documents"]}
        if (hit["accepted_at_utc"] != row["accepted_at_utc"] or hit["index_url"] != row["index"]["url"] or
                set(counts) != {row["primary"]["url"], *(source["url"] for source in row["exhibits"])}):
            raise ValueError(f"8-K retrieval and source review disagree: {row['accession']}")
        yield {
            **base(row, row["ticker"], row["primary"]["url"], row["index"]["url"], "8-K"),
            "exhibit": exhibit["url"],
            "metric": EARLY_METRICS[measure["role"]],
            "amount": measure["usd"],
            "qualifier": "approximately" if "approximate" in measure["qualifier"] else measure["qualifier"],
            "status": "early_disclosure", "label": "Early disclosure",
            "note": exhibit["note"], "quote": exhibit["quote"],
            "section": "EX-99.1 filed with this 8-K",
            "release_matches": [
                {"role": "Primary 8-K", "count": counts[row["primary"]["url"]]},
                *({"role": source["form"], "count": counts[source["url"]]} for source in row["exhibits"]),
            ],
        }
    if hits:
        raise ValueError("An early 8-K retrieval record has no source review")


def add_comparisons(rows):
    revision_dir = UPDATES / "Revisions"
    result = load(revision_dir / "full-results.json")
    unit_evidence = {
        row["after"]["accession"]: row["after"]
        for row in load(revision_dir / "development/source-pack.json")
        if row["after"]["unit_context"]
    }
    by_id = {row["accession"]: row for row in rows}
    reports = {row["accession"]: row for row in result["reports"]}
    if set(reports) != set(by_id) or len(result["adjacent_pairs"]) != 4:
        raise ValueError("Unexpected coverage in the full-report comparison")
    for pair in result["adjacent_pairs"]:
        before, after = by_id[pair["before"]], by_id[pair["after"]]
        if before["ticker"] != after["ticker"] or before["accepted"] >= after["accepted"] or "comparison" in after:
            raise ValueError(f"Invalid comparison dates or issuer: {pair['after']}")
        if any((row["url"], row["accepted_at_utc"]) !=
               (reports[row["accession"]]["url"], reports[row["accession"]]["accepted_at_utc"]) for row in (before, after)):
            raise ValueError(f"Comparison source differs from the timeline: {pair['after']}")
        comparison = {"status": pair["status"], "prior_url": before["url"]}
        if pair["status"] in {"revised", "repeated"}:
            candidate, = pair["candidates"]
            if candidate["status"] != pair["status"]:
                raise ValueError(f"Comparison candidates disagree: {pair['after']}")
            comparison.update(
                before_amount=candidate["before_usd"], after_amount=candidate["after_usd"],
                approximate=before["qualifier"] == after["qualifier"] == "approximately",
            )
            if evidence := unit_evidence.get(pair["after"]):
                proof = evidence["proof"]
                supporting = {after_block for _, after_block in candidate["supporting_block_pairs"]}
                block = next(row for row in reports[pair["after"]]["selected"] if row["block"] == proof["text"]["block"])
                if (block["block"] not in supporting or block["sha256"] != proof["text"]["block_sha256"] or
                        block["units_block"] != proof["unit_context"]["block"]):
                    raise ValueError(f"Annual units do not match the confirmed comparison: {pair['after']}")
                comparison["unit_label"] = evidence["unit_context"]
        elif pair["status"] != "review" or pair["candidates"]:
            raise ValueError(f"Unhandled full-report comparison result: {pair['after']}")
        after["comparison"] = comparison


def build():
    periodic, early = list(periodic_rows()), list(early_rows())
    add_comparisons(periodic)
    rows = sorted(periodic + early, key=lambda row: row["accepted"])
    if (len(periodic), len(early)) != (6, 3) or len({row["accession"] for row in rows}) != 9:
        raise ValueError("The fixed viewer dataset must contain six periodic and three early accessions")
    for row in rows:
        for field in ("url", "index", "exhibit"):
            if field in row:
                url = urlsplit(row[field])
                if url.scheme != "https" or url.hostname != "www.sec.gov":
                    raise ValueError(f"Invalid SEC source link: {row['accession']}")
    template = (HERE / "viewer.template.html").read_text(encoding="utf-8")
    if template.count("__FILING_DATA__") != 1:
        raise ValueError("The viewer data placeholder must appear exactly once")
    data = json.dumps(rows, ensure_ascii=False, separators=(",", ":")).replace("</", r"<\/")
    page = template.replace("__FILING_DATA__", data).encode("utf-8")
    (HERE / "index.html").write_bytes(page)
    with ZipFile(HERE / "ian-timeline.zip", "w") as archive:
        entry = ZipInfo("Hurricane-Ian.html", (2026, 12, 2, 0, 0, 0))
        entry.create_system = 0
        archive.writestr(entry, page)
    print(f"Built {HERE / 'index.html'} with {len(rows)} SEC acceptance events.")


if __name__ == "__main__":
    build()
