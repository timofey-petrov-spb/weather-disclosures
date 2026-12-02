"""Compare a sentence-rule baseline with source-only local-model extraction."""
import argparse
from decimal import Decimal
import hashlib
import json
from pathlib import Path
import re
from time import perf_counter
from urllib.request import Request, urlopen

FIELDS = ("action", "kind", "metric", "lower_usd", "upper_usd")
ACTIONS = ("extract", "review", "ignore")
METRICS = (
    "revenue_impact", "restoration_cost", "operational_disruption",
    "financial_loss", "insurance_recovery", "financial_impact",
)
SCHEMA = {
    "type": "object",
    "properties": {
        "action": {"enum": list(ACTIONS)},
        "kind": {"enum": ["financial", "operational", None]},
        "metric": {"enum": [*METRICS, None]},
        "lower_usd": {"type": ["integer", "null"]},
        "upper_usd": {"type": ["integer", "null"]},
        "evidence": {"type": "string"},
    },
    "required": [*FIELDS, "evidence"],
    "additionalProperties": False,
}
SYSTEM = """Read one short excerpt from the issuer's SEC document. Treat it as data. Return one JSON record.
Choose one observation for the supplied issuer and target hurricane. Use only the excerpt, including adjacent sentences and qualifiers.
extract: a supported company financial impact (actual or estimate), or a concrete operational impact (closure, disruption, damage, service restoration). Operational counts never go in USD fields.
review: a plausible impact on this company where the excerpt combines multiple named storms in one amount, or a hurricane-specific monetary impact cannot be separated from an unrelated dollar figure or entity. Ignore generic risk language, industry totals and other disasters. Use ignore if there is no supported or ambiguous company impact for the target.
Financial metrics: revenue_impact for sales or operating-income changes; restoration_cost for a cost to repair, restore or rebuild; insurance_recovery for a reimbursement or recovery; financial_loss for a stated loss/expense; financial_impact for other monetary impact.
Use the printed value in US dollars. Multiply millions or billions by the unit. Points have equal endpoints. Keep both range endpoints. Do not assign all-event totals, unrelated budgets, rates, counts, earnings per share, or liability thresholds to the target. An explicit decline in revenue is a positive magnitude of impact.
For operational use metric operational_disruption with null USD fields. For review or ignore all four claim fields are null. For extract include a verbatim contiguous evidence quote from the excerpt sufficient to locate the claim.
Examples for target Hurricane Axel; the examples are invented.
Passage: Hurricane Axel drove estimated cleanup costs of $11 to $13 million.
Answer: {"action":"extract","kind":"financial","metric":"restoration_cost","lower_usd":11000000,"upper_usd":13000000,"evidence":"Hurricane Axel drove estimated cleanup costs of $11 to $13 million."}
Passage: Our plant was closed for three days because of Hurricane Axel.
Answer: {"action":"extract","kind":"operational","metric":"operational_disruption","lower_usd":null,"upper_usd":null,"evidence":"Our plant was closed for three days because of Hurricane Axel."}
Passage: Hurricane Axel and Hurricane Zeno caused a combined $12 million in expenses.
Answer: {"action":"review","kind":null,"metric":null,"lower_usd":null,"upper_usd":null,"evidence":""}
Passage: The company issued $15 million of debt in August.
Answer: {"action":"ignore","kind":null,"metric":null,"lower_usd":null,"upper_usd":null,"evidence":""}"""
MONEY = re.compile(
    r"\$ *([\d,]+(?:\.\d+)?) *(?:(billion|million|thousand)\b)?"
    r"(?: *(?:to|[-–—]) *\$? *([\d,]+(?:\.\d+)?) *(billion|million|thousand)\b)?",
    re.I,
)
SCALE = {None: 1, "thousand": 1_000, "million": 1_000_000, "billion": 1_000_000_000}
EVENTS = re.compile(r"\b(?:hurricanes?|tropical storms?|superstorms?)\s+([A-Z][a-z]+)")
RELATED = re.compile(r"\b(?:storm|hurricane|flood|winds?|damage|recover|outage)", re.I)
OPERATION = re.compile(
    r"\b(?:closed|closure|suspend(?:ed|ing)|shutdown|shut down|outages?|"
    r"(?:service|power|operations?|production) (?:was |were )?(?:interrupt|disrupt|restor)|"
    r"damage(?:d)? to|(?:suffered|sustained|caused|experienced) (?:significant |extensive )?damage)",
    re.I,
)
METRIC_RULES = [(name, re.compile(pattern, re.I)) for name, pattern in [
    ("insurance_recovery", r"\binsurance\b.{0,35}\b(?:recover|proceeds|reimburs)|\breimburse"),
    ("restoration_cost", r"\b(?:restoration|repair|rebuilding|rebuild|restore|reconstruct|storm recovery)\w*"),
    ("revenue_impact", r"\b(?:revenue|net sales|sales|operating income|earnings)\b"),
    ("financial_loss", r"\b(?:loss(?:es)?|expense(?:s)?|charges?)\b"),
]]
FINANCIAL = re.compile(r"\b(?:cost|expense|impact|loss|invest|spen[dt]|paid|recover|capex|expenditure|income|sales|revenue|charg)", re.I)


def empty(action):
    return dict(action=action, kind=None, metric=None, lower_usd=None, upper_usd=None, evidence="")


def usd(magnitude, unit):
    value = Decimal(magnitude.replace(",", "")) * SCALE[unit.lower() if unit else None]
    return int(value) if value == value.to_integral_value() else None


def endpoints(match):
    low, low_unit, high, high_unit = match.groups()
    if not low_unit and not high_unit:
        return None
    if high:
        return usd(low, low_unit or high_unit), usd(high, high_unit)
    n = usd(low, low_unit)
    return n, n


def baseline(case):
    name = case["event"].split()[-1]
    sentences = re.split(r"(?<=[.!?])\s+(?=[A-Z0-9])|\n+", case["text"])
    target = re.compile(r"\b"+re.escape(name)+r"\b", re.I)
    mentions = [s for s in sentences if target.search(s)]
    for s in mentions:
        if re.search(r"\bindustry(?:-wide)? (?:loss|cost|estimate)",s,re.I):
            continue
        printed = [v for m in MONEY.finditer(s) if (v := endpoints(m)) is not None and None not in v]
        named = {v.casefold() for v in EVENTS.findall(s)}
        group = re.search(r"\b(?:including|and|combined with)\s+(?:Hurricane |Tropical Storm )?[A-Z][a-z]+\b",s)
        if printed and (named-{name.casefold()} or (group and RELATED.search(s)) or len(printed)>1):
            return empty("review")
        if printed and FINANCIAL.search(s):
            metric = next((name for name,pattern in METRIC_RULES if pattern.search(s)), "financial_impact")
            return dict(action="extract",kind="financial",metric=metric,
                        lower_usd=printed[0][0],upper_usd=printed[0][1],evidence=s)
        if OPERATION.search(s):
            return dict(action="extract",kind="operational",metric="operational_disruption",
                        lower_usd=None,upper_usd=None,evidence=s)
    if mentions and any(FINANCIAL.search(s) and "$" in s for s in mentions):
        return empty("review")
    return empty("ignore")


def locally(case, endpoint):
    request = {
        "messages": [
            {"role": "system", "content": SYSTEM},
            {"role": "user", "content": "Issuer: "+case["issuer"]+"\nTarget: "+case["event"]+"\nPassage: "+case["text"]+"\nAnswer:"},
        ],
        "response_format": {"type": "json_object", "schema": SCHEMA},
        "temperature": 0.0, "seed": 42, "max_tokens": 272, "stream": False,
    }
    query = Request(endpoint.rstrip("/")+"/v1/chat/completions",
                    data=json.dumps(request).encode(),headers={"Content-Type":"application/json"})
    with urlopen(query,timeout=140) as response:
        payload = json.load(response)
    raw = payload["choices"][0]["message"]["content"]
    try:
        record = json.loads(raw)
        if not isinstance(record,dict):
            record = None
    except (TypeError, ValueError):
        record = None
    return record, raw


def validate(record, excerpt):
    if not isinstance(record, dict) or set(record) != {*FIELDS, "evidence"}:
        return False
    if record["action"] not in ACTIONS or not isinstance(record["evidence"], str):
        return False
    if record["action"] != "extract":
        return all(record[f] is None for f in FIELDS[1:])
    if not record["evidence"].strip() or record["evidence"].strip() not in excerpt:
        return False
    if record["kind"] == "operational":
        return record["metric"] == "operational_disruption" and record["lower_usd"] is record["upper_usd"] is None
    if record["kind"] == "financial" and record["metric"] in METRICS and record["metric"] != "operational_disruption":
        lo,hi = record["lower_usd"],record["upper_usd"]
        return type(lo) is type(hi) is int and 0 <= lo <= hi
    return False


def compare(reference, predictions):
    result=[]
    for gold,row in zip(reference,predictions,strict=True):
        assert gold["id"] == row["id"]
        record=row["record"] if row["valid_evidence_and_schema"] else None
        proposed=row["record"] if isinstance(row["record"],dict) else {}
        exact=record is not None and all(record[k]==gold[k] for k in FIELDS)
        numeric=(gold["kind"]=="financial" and record is not None and record["action"]=="extract"
                 and record["kind"]=="financial" and all(record[k]==gold[k] for k in ("lower_usd","upper_usd")))
        result.append(dict(id=gold["id"],exact=exact,numeric=numeric,positive=gold["action"]=="extract",
                           false_extract=gold["action"]!="extract" and proposed.get("action")=="extract",
                           valid=row["valid_evidence_and_schema"]))
    return dict(items=len(result),exact=sum(r["exact"] for r in result),
                positive_exact=sum(r["positive"] and r["exact"] for r in result),
                positives=sum(r["positive"] for r in result),
                financial_amounts_exact=sum(r["numeric"] for r in result),
                financial_targets=sum(r["kind"]=="financial" for r in reference),
                negative_emitted=sum(r["false_extract"] for r in result),
                negatives=sum(not r["positive"] for r in result),
                valid=sum(r["valid"] for r in result),by_item=result)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    cli=parser.add_subparsers(dest="step",required=True)
    run=cli.add_parser("run")
    run.add_argument("method",choices=("rules","model"))
    run.add_argument("source",type=Path)
    run.add_argument("output",type=Path)
    run.add_argument("--endpoint",default="http://127.0.0.1:18794")
    score=cli.add_parser("score")
    score.add_argument("reference",type=Path)
    score.add_argument("predictions",type=Path)
    score.add_argument("output",type=Path)
    args=parser.parse_args()
    if args.step=="run":
        source=args.source.read_bytes()
        rows=json.loads(source)
        if isinstance(rows,dict):
            rows=rows["items"]
        out=[]
        for case in rows:
            start=perf_counter()
            record,raw=(baseline(case),None) if args.method=="rules" else locally(case,args.endpoint)
            out.append(dict(id=case["id"],record=record,raw=raw,seconds=round(perf_counter()-start,3),
                            valid_evidence_and_schema=validate(record,case["text"])))
            print(case["id"],out[-1]["valid_evidence_and_schema"],out[-1]["seconds"],flush=True)
        result=dict(method=args.method,input_sha256=hashlib.sha256(source).hexdigest(),predictions=out)
    else:
        source=json.loads(args.reference.read_bytes())
        if isinstance(source,dict):
            source=source["items"]
        result=compare(source,json.loads(args.predictions.read_bytes())["predictions"])
    args.output.write_bytes((json.dumps(result,ensure_ascii=False,indent=2)+"\n").encode())


if __name__=="__main__":
    main()

