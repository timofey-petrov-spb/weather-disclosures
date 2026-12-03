"""Run a local model on evidence from two filings and bind its choices to source amounts."""
import argparse
from decimal import Decimal
from hashlib import sha256
import json
from pathlib import Path
import re
from urllib.request import ProxyHandler, Request, build_opener

from predict import HERE, prior

DOLLARS = re.compile(r"(?<![\w$])(?P<symbol>US\s*\$|USD\s+|\$)\s*(?P<number>\d[\d,]*(?:\.\d+)?)"
                     r"(?:\s*(?P<scale>billion|million|thousand)\b)?(?![\d.]?\d)", re.I)
SCALES = {"thousand": 1_000, "million": 1_000_000, "billion": 1_000_000_000}
NET = re.compile(r"\b(?:net|retained|retention|after reinsurance)\b", re.I)
GROSS = re.compile(r"\b(?:gross|before (?:ceded )?reinsurance)\b", re.I)
MEASURES = ("incurred_losses", "losses_and_adjustment_expenses", "estimated_ultimate_losses",
            "retained_losses_and_allocated_expenses")
MODEL = {"repo": "Qwen/Qwen3-8B-GGUF", "revision": "7c41481f57cb95916b40956ab2f0b139b296d974",
         "file": "Qwen3-8B-Q4_K_M.gguf", "sha256": "d98cdcbd03e17ce47681435b5150e34c1417f50b5c0019dd560e4882c5745785",
         "runtime": "llama.cpp b12969", "context": 24576, "seed": 42, "temperature": 0, "max_tokens": 550}
SYSTEM = """Read the two SEC filings' evidence cards for the named insurer and storm. Choose one monetary observation on each date only if they concern the same storm, same insurer or named business, and same loss concept. Prefer consolidated incurred losses including loss-adjustment expenses and current cumulative windows, then an explicitly comparable narrower loss measure. Use a single-storm figure. Reject pooled or industry amounts, expected ranges or limits, ceded amounts, ratios, incremental development and post-tax or premium measures. For a table use the headings of the individual CHOICE. Estimated ultimate and incurred can have identical figures. Prefer the actual table to rounded narrative. Reinsurance labels must apply to the selected amount. Never infer net from the existence of reinsurance. Losses of a single reporting segment must have the same named segment on both dates.
Choose a CHOICE id available on the corresponding date. Supply a short exact quotation that supports its gross/net basis from the cited card or its context (including the selected cell's own headers), and its card number. Use basis 'net' for an explicitly retained loss. For a review use status review, empty choice, quote and scope, and basis/measure 'unknown'. No invented quotes or numbers. In reason state why these dates and accounting measures match or why you abstained. The software will compute the change. /no_think"""
SIDE = {"type": "object", "properties": {"choice": {"type": "string"}, "basis_card": {"type": "integer"},
        "quote": {"type": "string"}}, "required": ["choice", "basis_card", "quote"], "additionalProperties": False}
SCHEMA = {"type": "object", "properties": {"status": {"enum": ["compare", "review"]},
          "basis": {"enum": ["net", "gross", "unknown"]}, "measure": {"enum": [*MEASURES, "unknown"]},
          "scope": {"type": "string"}, "before": SIDE, "after": SIDE, "reason": {"type": "string"}},
          "required": ["status", "basis", "measure", "scope", "before", "after", "reason"], "additionalProperties": False}


def usd(display, factor):
    value = Decimal(display.replace(",", "")) * factor
    return int(value) if value >= 0 and value == value.to_integral_value() else None


def evidence(raw, event):
    from column_evidence import inspect_row
    from lxml import html
    import packets
    import prose

    doc = html.fromstring(raw)
    currency = prose.report_currency(doc)
    rows = packets.build(raw, event)
    cards = []
    for card in rows:
        choices = []
        if card["kind"] == "row":
            try:
                view = inspect_row(doc, card["xpath"])
            except ValueError:
                view = None
            if view and currency:
                descriptions = [x["text"] for x in view["unit_notes"]]
                scales = {m.lower() for t in descriptions for m in re.findall(r"\bin (thousands|millions|billions)\b", t, re.I)}
                if len(scales) == 1 and not any(prose.base.FOREIGN.search(t) for t in descriptions):
                    scale, = scales
                    for cell in view["values"]:
                        match = re.fullmatch(r"\$?\s*(\d[\d,]*(?:\.\d+)?)", cell["text"])
                        if cell["kind"] != "number" or not match:
                            continue
                        headers = [x["text"] for x in cell["headers"]]
                        if not headers or not any(x["describes_measure"] for x in cell["headers"]):
                            continue
                        choices.append({"text": cell["text"], "usd": usd(match[1], SCALES[scale[:-1]]),
                                        "xpath": cell["xpath"], "headers": headers, "units": descriptions})
        else:
            body = card["body"]
            for m in DOLLARS.finditer(body):
                scale = (m["scale"] or "").lower()
                if not scale:
                    continue
                if m["symbol"].strip() == "$" and (not currency or prose.base.FOREIGN.search(body)):
                    continue
                choices.append({"text": m[0], "usd": usd(m["number"], SCALES[scale]), "xpath": card["xpath"],
                                "offset_in_excerpt": m.start(), "headers": []})
        choices = [c for c in choices if c["usd"] is not None]
        for j, choice in enumerate(choices, 1):
            choice["id"] = f'{card["card"]}.{j}'
        cards.append({**card, "choices": choices})
    return cards


def validate(pair, proposal):
    result = {"id": pair["id"], "status": "review", "reason": proposal.get("reason", "No usable response")}
    if proposal.get("status") != "compare":
        return result
    basis = proposal["basis"]
    measure = proposal["measure"]
    if basis not in ("net", "gross") or measure not in MEASURES or not proposal["scope"].strip():
        raise ValueError("Incomplete financial definition")
    basis_word = NET if basis == "net" else GROSS
    endpoints = {}
    for side in ("before", "after"):
        claim = proposal[side]
        choices = [(c, amount) for c in pair[side]["cards"] for amount in c["choices"] if amount["id"] == claim["choice"]]
        if len(choices) != 1:
            raise ValueError("Choice not present in the filing")
        card, amount = choices[0]
        if pair["event"].split()[-1].casefold() not in (card["body"] + " " + " ".join(card["context"])).casefold():
            raise ValueError("Event absent from choice context")
        supporting = [c for c in pair[side]["cards"] if c["card"] == claim["basis_card"]]
        quote = claim["quote"].strip()
        if len(supporting) != 1 or len(quote) < 8 or not basis_word.search(quote):
            raise ValueError("No explicit support for accounting basis")
        texts = [supporting[0]["body"], *supporting[0]["context"]]
        if supporting[0]["card"] == card["card"]:
            texts.extend(amount["headers"])
            texts.extend(amount.get("units", []))
        if not any(quote in t for t in texts):
            raise ValueError("Basis quotation is not verbatim")
        headers = " ".join(amount["headers"])
        if (re.search("estimated ultimate", headers, re.I) and measure != "estimated_ultimate_losses"
                or re.search("losses incurred", headers, re.I) and measure == "estimated_ultimate_losses"):
            raise ValueError("Claimed measure conflicts with the monetary cell header")
        if ((basis == "net" and GROSS.search(headers) and not NET.search(headers))
                or (basis == "gross" and NET.search(headers) and not GROSS.search(headers))):
            raise ValueError("Accounting basis conflicts with the monetary cell header")
        endpoints[side] = {"amount": amount, "basis_quote": quote, "basis_card": claim["basis_card"],
                           "accession": pair[side]["accession"]}
    first, last = (endpoints[s]["amount"]["usd"] for s in ("before", "after"))
    return {**result, "status": "revised" if first != last else "repeated", "basis": basis, "measure": measure,
            "scope": proposal["scope"], "before_usd": first, "after_usd": last, "delta_usd": last-first, **endpoints}


def infer(pair, port, alias="hurricane-8b"):
    view = {"issuer": pair["issuer"], "event": pair["event"]}
    for side in ("before", "after"):
        filing = pair[side]
        view[side] = {"report_date": filing["report_date"], "cards": []}
        for c in filing["cards"]:
            choices = [{"id": a["id"], "shown": a["text"], "headers": a["headers"]} for a in c["choices"]]
            view[side]["cards"].append({"card": c["card"], "text": c["body"], "context": c["context"], "choices": choices})
    body = {"model": alias, "messages": [{"role": "system", "content": SYSTEM},
            {"role": "user", "content": json.dumps(view, ensure_ascii=False)}], "temperature": 0, "seed": 42,
            "max_tokens": MODEL["max_tokens"], "chat_template_kwargs": {"enable_thinking": False},
            "response_format": {"type": "json_schema", "json_schema": {"name": "pair", "schema": SCHEMA}}}
    rq = Request(f"http://127.0.0.1:{port}/v1/chat/completions", data=json.dumps(body).encode(),
                 headers={"Content-Type": "application/json"})
    with build_opener(ProxyHandler({})).open(rq, timeout=360) as response:
        reply = json.load(response)["choices"][0]
    content = reply["message"]["content"]
    error = None
    try:
        decision = validate(pair, json.loads(content))
    except (ValueError, KeyError, TypeError, AttributeError) as exc:
        error = str(exc)
        decision = {"id": pair["id"], "status": "review", "reason": "Model output failed source validation."}
    return {"id": pair["id"], "raw_output": content, "finish_reason": reply["finish_reason"],
            "validation_error": error, "decision": decision}


def make_packets(manifest, directory):
    result = []
    for case in manifest:
        row = {k: case[k] for k in ("id", "event", "issuer")}
        for side in ("before", "after"):
            meta = case[side]
            data = (directory / (meta["accession"] + ".htm")).read_bytes()
            if sha256(data).hexdigest() != meta["sha256"]:
                raise ValueError("Changed original filing")
            row[side] = {**meta, "cards": evidence(data, row["event"])}
        result.append(row)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("--raw-dir", required=True, type=Path)
    parser.add_argument("--output-dir", required=True, type=Path)
    parser.add_argument("--port", type=int, default=18798)
    parser.add_argument("--alias", choices=("hurricane-8b", "hurricane-1p5b"), default="hurricane-8b")
    args = parser.parse_args()
    prior.verify_hashes(HERE, prior.load(HERE / "freeze.json")["sha256"])
    packets = make_packets(prior.load(args.manifest), args.raw_dir)
    args.output_dir.mkdir(exist_ok=True, parents=True)
    (args.output_dir / "packets.json").write_bytes((json.dumps(packets, indent=2) + "\n").encode())
    answers = [infer(p, args.port, args.alias) for p in packets]
    (args.output_dir / "model-decisions.json").write_bytes((json.dumps(answers, indent=2) + "\n").encode())
