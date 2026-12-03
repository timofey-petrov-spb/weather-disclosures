"""Compare storm-specific loss measures found in two complete SEC filings."""
from datetime import date, datetime
from hashlib import sha256
from pathlib import Path
import re
from urllib.parse import urlsplit


SUBJECT = ("basis", "measure", "entity_scope", "footprint")
ACCESSION = re.compile(r"[0-9]{10}-[0-9]{2}-[0-9]{6}")


def filing_details(side):
    accession = side["accession"]
    url = urlsplit(side["url"])
    match = re.fullmatch(r"/Archives/edgar/data/(\d+)/(\d{18})/[^/]+", url.path, re.I)
    if (not ACCESSION.fullmatch(accession) or url.scheme != "https" or url.hostname != "www.sec.gov"
            or not match or match[2] != accession.replace("-", "")):
        raise ValueError(f"Unverified SEC accession or URL: {accession}")
    accepted = datetime.fromisoformat(side["accepted_at_utc"].replace("Z", "+00:00"))
    end = date.fromisoformat(side["report_date"])
    if accepted.utcoffset() is None or end > accepted.date():
        raise ValueError(f"Inconsistent reporting or acceptance date for {accession}")
    return int(match[1]), accepted, end


def windows(candidates, target_event, report_end):
    """Keep the widest disclosed period ending on the filing's own report date per subject."""
    groups = {}
    for row in candidates:
        if row["event"].casefold() != target_event.casefold() or not row["entity_scope"] or not row["measure"]:
            continue
        start, end = (date.fromisoformat(row[k]) for k in ("period_start", "period_end"))
        if end != report_end or start > end:
            continue
        if row["basis"] not in ("gross", "net") or type(row["usd"]) is not int or row["usd"] < 0:
            raise ValueError("Locator returned an invalid accounting basis or loss magnitude")
        key = tuple(row[k] for k in SUBJECT)
        group = groups.setdefault(key, [])
        if not group or row["period_start"] < group[0]["period_start"]:
            groups[key] = [row]
        elif row["period_start"] == group[0]["period_start"]:
            group.append(row)
    return groups


def choose(pair, earlier, later):
    meta = [filing_details(pair[name]) for name in ("before", "after")]
    (first_cik, first_time, first_end), (next_cik, next_time, next_end) = meta
    result = {"id": pair["id"], "status": "review", "basis": None, "before_usd": None, "after_usd": None,
              "delta_usd": None, "before": None, "after": None,
              "before_candidates": len(earlier), "after_candidates": len(later)}
    if first_cik != next_cik or pair["before"]["accession"] == pair["after"]["accession"]:
        return {**result, "reason": "unmatched_issuer_or_same_filing"}
    if not (first_time < next_time and first_end < next_end):
        return {**result, "reason": "reporting_or_disclosure_dates_do_not_advance"}
    left = windows(earlier, pair["event"], first_end)
    right = windows(later, pair["event"], next_end)
    shared = left.keys() & right.keys()
    if not shared:
        return {**result, "reason": "no_matching_loss_measure_in_current_reporting_periods"}
    if len(shared) != 1:
        return {**result, "reason": "several_comparable_loss_measures"}
    key, = shared
    a, b = left[key], right[key]
    if any(len({row["usd"] for row in group}) != 1 for group in (a, b)):
        return {**result, "reason": "conflicting_amounts_in_same_scope_and_window"}
    old, new = a[0], b[0]
    if not new["period_start"] <= old["period_start"]:
        return {**result, "reason": "reporting_windows_do_not_nest"}
    delta = new["usd"] - old["usd"]
    return {**result, "status": "revised" if delta else "repeated", "basis": old["basis"],
            "before_usd": old["usd"], "after_usd": new["usd"], "delta_usd": delta,
            "before": old, "after": new, "reason": "same_storm_loss_measure_in_dated_reports"}


def run_pair(pair, folder):
    from locator import locate

    candidates = []
    for key in ("before", "after"):
        filing = pair[key]
        filing_details(filing)
        path = Path(folder) / (filing["accession"] + ".htm")
        raw = path.read_bytes()
        if sha256(raw).hexdigest() != filing["sha256"]:
            raise ValueError(f"Original filing hash differs for {filing['accession']}")
        candidates.append(locate(raw, pair["event"]))
    return choose(pair, *candidates)
