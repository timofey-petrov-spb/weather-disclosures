"""Reopen the released numerical evidence and the four hand-checked IPC/Odyssey anchors."""
import argparse
from hashlib import sha256
from pathlib import Path
import re
import sys

from lxml import html

from experiment import HERE, STACKED, POLICIES, load, panel_inputs, predict
sys.path.insert(0, str(STACKED.parent))
from locator import visible


def resolve(doc, xpath):
    path = re.sub(r"/([\w-]+:[\w-]+)", r"/*[name()='\1']", xpath)
    node, = doc.xpath(path)
    return node


def verify_observation(doc, row):
    spans = row["evidence"]
    for proof in spans.values():
        if not isinstance(proof, dict) or "xpath" not in proof:
            continue
        node = resolve(doc, proof["xpath"])
        actual = visible(node)
        text = proof["text"]
        if text not in actual:
            raise ValueError(f"Different source text at {proof['xpath']}")
        if "start" in proof and actual[proof["start"]:proof["end"]] != text:
            raise ValueError(f"Different source offsets at {proof['xpath']}")
    return resolve(doc, spans["amount"]["xpath"]), spans["amount"]["text"]


def verify(panel, directory):
    cases, _ = panel_inputs(panel)
    archived = load(HERE / (panel + "-run.json"))
    anchors = load(STACKED / "unseen/source-audit.json") if panel == "ipc_odyssey" else []
    count = 0
    for case in cases:
        channels = archived["sources"][case["id"]]
        pred = predict(case, channels, POLICIES["combined"])
        if pred["status"] == "review":
            continue
        for side in ("before", "after"):
            source = case[side]
            data = (directory / (source["accession"] + ".htm")).read_bytes()
            if sha256(data).hexdigest() != source["sha256"]:
                raise ValueError("Original differs")
            doc = html.fromstring(data, parser=html.HTMLParser(encoding="utf-8"))
            node, text = verify_observation(doc, pred[side])
            if anchors:
                audit, = [a for a in anchors if a["id"] == case["id"] and a["side"] == side]
                target, = [a for a in audit["support"] if a["role"] == "event value"]
                expected_node = resolve(doc, target["xpath"])
                same_location = (node is expected_node or expected_node in node.iterancestors() or
                                 node in expected_node.iterancestors())
                if not same_location or audit["display_value"] not in text or audit["display_value"] not in target["text"]:
                    raise ValueError(f"Different event passage/cell for {case['id']} {side}")
            count += 1
    return count


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("panel", choices=("laura", "reopened", "ipc_odyssey", "transfer"))
    parser.add_argument("--raw-dir", type=Path, required=True)
    args = parser.parse_args()
    print(f"{verify(args.panel, args.raw_dir)} released endpoints reopened at the cited SEC source locations.")
