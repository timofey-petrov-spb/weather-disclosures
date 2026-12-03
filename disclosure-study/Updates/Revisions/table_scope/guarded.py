"""Recheck regional row coverage and calendar-year scope before promoting a table result."""
import argparse
import json
from pathlib import Path
import re

import table_method


ANNUAL = re.compile(r"(?:for\s+)?(?:the\s+)?(?:(?:past|last|previous)\s+)?"
                    r"(?:(?:one|two|three|[1-3])\s+)?calendar years?\.?", re.I)


def compare_pair(pair):
    result = table_method.compare_pair(pair)
    if result["status"] == "review" or result["reason"] != "single_storm_reported_loss_in_nested_windows":
        return result
    before, after = pair["before"], pair["after"]
    reason = None
    for side in (before, after):
        stated = " ".join(table_method.quoted(side, "period_definition").split())
        if stated and not ANNUAL.fullmatch(stated):
            reason = "unconfirmed_full_calendar_year_definition"
            break
    if table_method.quoted(before, "column_context").strip().casefold() == "total":
        anchors = [" ".join(table_method.quoted(side, "event_anchor").split()).casefold()
                   for side in (before, after)]
        if anchors[0] != anchors[1]:
            reason = "event_row_footprints_differ"
    if reason:
        return {**result, "status": "review", "reason": reason, "basis": None, "delta_usd": None,
                "before_usd": None, "after_usd": None, "before_evidence": None, "after_evidence": None}
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    args = parser.parse_args()
    print(json.dumps([compare_pair(pair) for pair in json.loads(args.source.read_bytes())], indent=2))
