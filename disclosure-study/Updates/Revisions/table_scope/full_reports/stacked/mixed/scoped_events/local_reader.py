"""Run the pinned local proposal model over the same source packets, without reference labels."""
import argparse
import json
from pathlib import Path
from urllib.request import ProxyHandler, Request, build_opener

from review_score import endpoint
from run import HERE, load

SIDE = {"type": ["object", "null"], "properties": {
    "card": {"type": "integer"}, "amount": {"type": "string"}, "scale": {"type": "integer", "enum": [1,1000,1000000,1000000000]},
    "basis": {"type": "string", "enum": ["net","gross"]}, "quote": {"type": "string"}},
    "required": ["card","amount","scale","basis","quote"], "additionalProperties": False}
SCHEMA = {"type":"object", "properties":{"status":{"type":"string","enum":["review","repeated","revised"]},
          "before":SIDE,"after":SIDE,"reason":{"type":"string"}},"required":["status","before","after","reason"],"additionalProperties":False}
SYSTEM = (HERE / "reading-instructions.txt").read_text(encoding="utf-8") + (
    "\nFor this single packet return only a JSON object with status, before, after, reason. "
    "The software attaches its ID. Omit XML paths from quotations. For abstention use null for both dates.")
MODEL = {"repository":"Qwen/Qwen2.5-1.5B-Instruct-GGUF","file":"qwen2.5-1.5b-instruct-q4_k_m.gguf",
         "sha256":"6a1a2eb6d15622bf3c96857206351ba97e1af16c30d7a74ee38970e434e9407e","runtime":"llama.cpp b12969",
         "temperature":0.0,"seed":42,"max_tokens":630,"context":16384}


def apply_gate(packet, proposal):
    """Treat malformed, unsupported, or inconsistent numerical releases as referrals."""
    response = {**proposal, "id":packet["id"]}
    try:
        if response["status"] == "review":
            if response["before"] is not None or response["after"] is not None:
                raise ValueError("abstention with numerical fields")
        else:
            before, after = [endpoint(response[name], packet[name]) for name in ("before","after")]
            if response["before"]["basis"] != response["after"]["basis"] or response["status"] != ("repeated" if before == after else "revised"):
                raise ValueError("different accounting basis or inconsistent status")
        return response, None
    except (ValueError, KeyError, TypeError) as error:
        return {"id":packet["id"],"status":"review","before":None,"after":None,"reason":"Literal evidence gate failed."}, str(error)


def infer(packet, port):
    # The HTTP destination is fixed to localhost. Run the server with the pinned weights.
    view = {k:v for k,v in packet.items() if k not in ("before","after")}
    for side in ("before","after"):
        view[side] = {**packet[side], "cards":[{k:v for k,v in c.items() if k != "xpath"} for c in packet[side]["cards"]]}
    body = {"model":"filings-qwen","messages":[{"role":"system","content":SYSTEM},{"role":"user","content":json.dumps(view,ensure_ascii=False)}],
            "temperature":0,"seed":42,"max_tokens":630,"response_format":{"type":"json_schema","json_schema":{"name":"observations","schema":SCHEMA}}}
    rq = Request(f"http://127.0.0.1:{port}/v1/chat/completions",data=json.dumps(body).encode(),headers={"Content-Type":"application/json"})
    with build_opener(ProxyHandler({})).open(rq,timeout=240) as stream:
        reply = json.load(stream)
    choice = reply["choices"][0]
    content = choice["message"]["content"]
    try:
        parsed = json.loads(content)
        if not isinstance(parsed, dict):
            raise ValueError("Expected object")
    except (ValueError, TypeError):
        parsed = {}
    decision, rejected = apply_gate(packet, parsed)
    return {"id":packet["id"],"model_reply":content,"finish_reason":choice["finish_reason"],"validation_error":rejected,"decision":decision}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("packets",type=Path)
    parser.add_argument("--port",type=int,default=18797)
    args = parser.parse_args()
    print(json.dumps({"model":MODEL,"readings":[infer(p,args.port) for p in load(args.packets)]},indent=2))
