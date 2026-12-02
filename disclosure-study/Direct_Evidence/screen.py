"""Find direct textual support for an already proposed storm-related USD amount."""

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from extract_context import FOREIGN, money_terms


SEPARATOR = re.compile(r"(?:\[\s*(?:…|\.{3})\s*\]|\.{3}|…|\n|;|[!?]|\.(?=\s|$))")
STORM_TYPE = r"(?:hurricane|super\s?storm|tropical storm)"
EFFECT = re.compile(r"^\s+(?:(?:directly|also|adversely|negatively)\s+)?(?:caused|reduced|increased|resulted in|led to|required|cost|lowered|decreased|accounted for|had an? (?:estimated |adverse |negative )?impact)\b", re.I)
LINK = re.compile(r"\b(?:as a (?:direct )?result of|because of|due to|attributable to|resulting from|caused by|related to|associated with|arising from|resulted from|result of|impact of|impacts of|effects of|damage from|losses from|costs from)\s+(?:the\s+)?$", re.I)
QUALIFIED = re.compile(r"\b(?:and|or|but|whereas|while|however|separately|along with|as well as|among|including|combined|partly|partially|in part|primarily|mainly|principally|offset|respectively|unrelated|excluding|except|did not|was not|were not|no material|could|might|catastrophe bond|donation|industrywide|industry-wide)\b", re.I)
METRICS = {
    "revenue_impact": r"revenues?|sales",
    "restoration_cost": r"restoration|repairs?|rebuilding|reconstruction",
    "financial_loss": r"loss(?:es)?|damages?|impairment|charges?|write[- ]offs?",
    "financial_impact": r"earnings|income|costs?|loss(?:es)?|expenses?|EBITDA\w*|margins?|charges?|damages?|cash flows?|impact|expenditures?|impairment|proceeds|recover(?:y|ies)|deductibles?",
}


def direct_quote(case):
    proposed = case["proposed"]
    low, high = proposed["lower_usd"], proposed["upper_usd"]
    metric = METRICS.get(proposed["metric"])
    if not metric or type(low) is not int or type(high) is not int or not 0 <= low <= high:
        return "unsupported_candidate_format", None
    name = case["event"].split()[-1]
    target = re.compile(rf"\b{STORM_TYPE}\s+{re.escape(name)}\b", re.I)
    starts = 0
    found = False
    for boundary in list(SEPARATOR.finditer(case["text"])) + [None]:
        end = boundary.start() if boundary else len(case["text"])
        string = case["text"][starts:end]
        offset = starts
        starts = boundary.end() if boundary else end
        if not (event := target.search(string)):
            continue
        amounts = list(money_terms(string))
        if len(amounts) != 1 or amounts[0][1] != (low, high):
            continue
        found = True
        if QUALIFIED.search(string) or FOREIGN.search(string) or len(re.findall(rf"\b{STORM_TYPE}\b", string, re.I)) != 1:
            continue
        if not re.search(rf"\b(?:{metric})\b", string, re.I):
            continue
        amount = amounts[0][0]
        explicit_link = LINK.search(string[:event.start()])
        event_as_subject = EFFECT.match(string[event.end():]) and event.end() <= amount.start()
        if not (explicit_link or event_as_subject):
            continue
        quote = string.strip()
        begin = offset + len(string) - len(string.lstrip())
        return "direct_local_link", {"start": begin, "end": begin + len(quote), "text": quote}
    return ("no_unambiguous_link" if found else "no_single_local_amount_and_event"), None


def screen(sources):
    rows = []
    for case in sources:
        reason, quote = direct_quote(case)
        rows.append({"id": case["id"], "needs_review": quote is None, "reason": reason, "evidence": quote})
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    raw = args.source.read_bytes()
    result = {"method": "direct_local_link_v1", "input_sha256": hashlib.sha256(raw).hexdigest(),
              "predictions": screen(json.loads(raw))}
    args.output.write_bytes((json.dumps(result, indent=2, ensure_ascii=False) + "\n").encode())


if __name__ == "__main__":
    main()
