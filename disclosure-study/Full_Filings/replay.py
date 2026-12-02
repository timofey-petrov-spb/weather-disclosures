"""Replay the filing watchlist as of an EDGAR acceptance cutoff."""

import argparse
import gzip
import hashlib
import json
import re
import subprocess
import time
from datetime import datetime
from pathlib import Path
from tempfile import NamedTemporaryFile

ROOT = Path(__file__).resolve().parent
PROTOCOL = json.loads((ROOT / "protocol.json").read_text(encoding="utf-8"))
MANIFEST_PATH = ROOT / "filing-manifest.json"
TEXT_PATH = ROOT / "filing-text.json.gz"
LABEL_PATH = ROOT / "manual-reference.json"
ALIAS_PATH = ROOT / "event-alias.json"
EVENT_NAME = re.compile(PROTOCOL["keyword_regex"], re.IGNORECASE)
STORM_CONTEXT = re.compile(
    r"\bhurrican\w*\b|\btropical (?:storm|cyclone)\b|\b(?:severe|wind) storms?\b"
    r"|\bstorm[- ](?:restoration|damage|cost\w*)\b|\b(?:flooding|natural disasters?)\b"
    r"|\b[A-Z][a-z]+ 20\d{2} storm\b|\b(?:high winds|power outages)\b",
    re.IGNORECASE,
)


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def as_time(value):
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.utcoffset() is None:
        raise ValueError(f"Timestamp needs an offset: {value}")
    return parsed


def get(url, user_agent):
    data = subprocess.run(
        ["curl", "--fail", "--silent", "--show-error", "--max-time", "45",
         "--user-agent", user_agent, url],
        check=True, capture_output=True,
    ).stdout
    time.sleep(0.3)
    return data


def full_visible_text(raw):
    from lxml import html

    document = html.fromstring(raw, parser=html.HTMLParser(encoding="utf-8"))
    hidden = document.xpath(
        "//head | //script | //style | //noscript | //*[@hidden] | "
        "//*[local-name()='ix:hidden' or local-name()='ix:header'] | "
        "//*[contains(translate(@style, ' ', ''), 'display:none')]"
    )
    for node in hidden:
        if node.getparent() is not None:
            node.drop_tree()
    for node in document.xpath("//div | //p | //table | //tr | //td | //th | //li | //br"):
        node.tail = " " + (node.tail or "")
        if node.tag in {"div", "p", "td", "th", "li"}:
            node.text = " " + (node.text or "")
    return " ".join(document.text_content().split())


def freeze_sources(user_agent, corpus=ROOT, window=PROTOCOL):
    start = as_time(window.get("acceptance_window_start_utc", PROTOCOL["trigger_at_utc"]))
    end = as_time(window["acceptance_cutoff_exclusive_utc"])
    filings = {}
    snapshots = {}
    for issuer in PROTOCOL["watchlist"]:
        cik = issuer["cik"]
        submissions_url = f"https://data.sec.gov/submissions/CIK{cik.zfill(10)}.json"
        submissions = json.loads(get(submissions_url, user_agent))
        tables = [submissions["filings"]["recent"]]
        for older in submissions["filings"]["files"]:
            if older["filingFrom"] <= end.date().isoformat() and older["filingTo"] >= start.date().isoformat():
                tables.append(json.loads(get(f"https://data.sec.gov/submissions/{older['name']}", user_agent)))
        for table in tables:
            fields = ("accessionNumber", "form", "acceptanceDateTime", "filingDate", "reportDate", "primaryDocument")
            for accession, form, accepted, filed, period, primary in zip(*(table[key] for key in fields), strict=True):
                if form not in PROTOCOL["forms"]:
                    continue
                if not accepted:
                    if start.date().isoformat() <= filed <= end.date().isoformat():
                        raise ValueError(f"Missing acceptance timestamp for {accession}")
                    continue
                if start <= as_time(accepted) < end:
                    if accession not in filings:
                        url = f"https://www.sec.gov/Archives/edgar/data/{cik}/{accession.replace('-', '')}/{primary}"
                        print(f"Fetching {issuer['name']} {form} {accession}", flush=True)
                        raw = get(url, user_agent)
                        visible = full_visible_text(raw)
                        if len(visible) < 10_000 or "Your Request Originates from an Undeclared Automated Tool" in visible:
                            raise ValueError(f"No full filing text at {url}")
                        snapshots[accession] = visible
                        filings[accession] = {
                            "accession": accession, "form": form, "accepted_at_utc": accepted,
                            "filing_date": filed, "report_period": period, "issuers": [],
                            "url": url, "index_url": f"{url.rsplit('/', 1)[0]}/{accession}-index.htm",
                            "raw_html_bytes": len(raw), "raw_html_sha256": sha256(raw),
                            "visible_text_characters": len(visible),
                            "visible_text_sha256": sha256(visible.encode("utf-8")),
                        }
                    filings[accession]["issuers"].append({"cik": cik, "name": issuer["name"], "submissions_url": submissions_url})
    ordered = sorted(filings.values(), key=lambda row: as_time(row["accepted_at_utc"]))
    (corpus / MANIFEST_PATH.name).write_text(json.dumps(ordered, indent=2) + "\n", encoding="utf-8")
    packed = json.dumps(snapshots, ensure_ascii=False, sort_keys=True).encode("utf-8")
    (corpus / TEXT_PATH.name).write_bytes(gzip.compress(packed, mtime=0))


def contexts(regex, full_text, radius):
    return [full_text[max(0, match.start() - radius):match.end() + radius] for match in regex.finditer(full_text)]


def restore_sources(user_agent, corpus):
    """Rebuild the archived text from the exact accessions in the published manifest."""
    manifest = json.loads((corpus / MANIFEST_PATH.name).read_text(encoding="utf-8"))
    snapshots = {}
    for filing in manifest:
        accession = filing["accession"]
        visible = full_visible_text(get(filing["url"], user_agent))
        if sha256(visible.encode("utf-8")) != filing["visible_text_sha256"]:
            raise ValueError(f"SEC text differs from the frozen snapshot for {accession}")
        snapshots[accession] = visible
    content = json.dumps(snapshots, ensure_ascii=False, sort_keys=True).encode("utf-8")
    with NamedTemporaryFile(dir=corpus, delete=False) as handle:
        tmp = Path(handle.name)
    try:
        tmp.write_bytes(gzip.compress(content, mtime=0))
        tmp.replace(corpus / TEXT_PATH.name)
    finally:
        tmp.unlink(missing_ok=True)


def match_dossier(filing, full_text, dossier):
    admitted_at = as_time(dossier["conservative_availability_proxy_utc"])
    accepted_at = as_time(filing["accepted_at_utc"])
    if accepted_at < admitted_at or dossier["parent_cik"] not in {issuer["cik"] for issuer in filing["issuers"]}:
        return []
    heading = re.compile(dossier["heading_regex"], re.IGNORECASE)
    qualifiers = [re.compile(pattern, re.IGNORECASE) for pattern in dossier["required_local_patterns"]]
    return [window for window in contexts(heading, full_text, 800) if all(re.search(pattern, window) for pattern in qualifiers)]


def report(as_of, review, use_alias, corpus=ROOT, recorded=False):
    manifest = json.loads((corpus / MANIFEST_PATH.name).read_text(encoding="utf-8"))
    if recorded:
        signals = json.loads((corpus / "match-counts.json").read_text(encoding="utf-8"))
        if set(signals) != {filing["accession"] for filing in manifest}:
            raise ValueError("Archived match counts and accession manifest differ")
    else:
        snapshots = json.loads(gzip.decompress((corpus / TEXT_PATH.name).read_bytes()))
    labels = json.loads((corpus / LABEL_PATH.name).read_text(encoding="utf-8")) if not review else {}
    dossier = json.loads(ALIAS_PATH.read_text(encoding="utf-8")) if use_alias else None
    rows = []
    events = {issuer["name"]: {"first_lead": None, "first_relevant": None} for issuer in PROTOCOL["watchlist"]}
    start = as_time(PROTOCOL["trigger_at_utc"])
    for filing in manifest:
        accepted = as_time(filing["accepted_at_utc"])
        if accepted > as_of:
            continue
        accession = filing["accession"]
        if recorded:
            keyword_count, alias_count = signals[accession]
            if not use_alias:
                alias_count = 0
        else:
            visible = snapshots[accession]
            if sha256(visible.encode("utf-8")) != filing["visible_text_sha256"]:
                raise ValueError(f"Corrupt text snapshot for {accession}")
            matches = contexts(EVENT_NAME, visible, 250)
            keyword_count = len(matches)
            alias_count = len(match_dossier(filing, visible, dossier)) if dossier else 0
        row = {**filing, "keyword_matches": keyword_count, "alias_matches": alias_count,
               "lead": bool(keyword_count or alias_count)}
        if review:
            row.update(keyword_contexts=matches, broad_storm_contexts=contexts(STORM_CONTEXT, visible, 234))
        else:
            row["relevant"] = labels[accession]["relevant"]
            when = {"accession": accession, "accepted_at_utc": filing["accepted_at_utc"],
                    "elapsed_hours_from_nhc_update": round((accepted - start).total_seconds() / 3600, 3)}
            for issuer in filing["issuers"]:
                times = events[issuer["name"]]
                if row["lead"] and times["first_lead"] is None:
                    times["first_lead"] = when
                if row["relevant"] and times["first_relevant"] is None:
                    times["first_relevant"] = when
        rows.append(row)
    output = {"method": "name_and_docket_alias" if use_alias else "name_only", "as_of": as_of.isoformat(), "filings": rows}
    if recorded:
        output["retrieval_input"] = "archived per-accession hit counts"
    if not review:
        tp = sum(row["lead"] and row["relevant"] for row in rows)
        fp = sum(row["lead"] and not row["relevant"] for row in rows)
        fn = sum(not row["lead"] and row["relevant"] for row in rows)
        tn = len(rows) - tp - fp - fn
        output.update(counts={"tp": tp, "fp": fp, "fn": fn, "tn": tn},
                      precision=tp / (tp + fp) if tp + fp else None,
                      recall=tp / (tp + fn) if tp + fn else None,
                      first_acceptance_by_issuer=events)
    print(json.dumps(output, indent=2, ensure_ascii=True))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    source_mode = parser.add_mutually_exclusive_group()
    source_mode.add_argument("--freeze", action="store_true", help="Rebuild the SEC manifest and full text archive")
    source_mode.add_argument("--restore", action="store_true", help="Fetch and verify only the pinned filings")
    source_mode.add_argument("--recorded", action="store_true", help="Score archived per-accession hits offline")
    parser.add_argument("--user-agent", help="Identifying User-Agent for SEC data access")
    parser.add_argument("--review", action="store_true", help="Print named and broad weather contexts for human review")
    parser.add_argument("--alias", action="store_true", help="Apply the exploratory PPL event dossier")
    parser.add_argument("--forward", action="store_true", help="Use the separate chronological transfer corpus")
    parser.add_argument("--as-of", type=as_time, help="UTC or offset ISO-8601 acceptance threshold")
    args = parser.parse_args()
    corpus = ROOT / "Forward" if args.forward else ROOT
    window = json.loads((corpus / "window.json").read_text(encoding="utf-8")) if args.forward else PROTOCOL
    if args.recorded and args.review:
        parser.error("--review requires the complete filing texts")
    if args.freeze or args.restore:
        if not args.user_agent:
            parser.error("SEC downloads require an identifying --user-agent")
        if args.restore:
            restore_sources(args.user_agent, corpus)
        else:
            freeze_sources(args.user_agent, corpus, window)
    else:
        if not args.recorded and not (corpus / TEXT_PATH.name).is_file():
            parser.error("Run with --recorded for offline scores, or --restore --user-agent followed by your contact to fetch the filings")
        as_of = args.as_of or as_time(window["acceptance_cutoff_exclusive_utc"])
        report(as_of, args.review, args.alias, corpus, args.recorded)


if __name__ == "__main__":
    main()
