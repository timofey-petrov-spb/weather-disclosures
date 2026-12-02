"""Reconstruct continuous SEC context from frozen USD proposal inputs."""

import argparse
from decimal import Decimal
import hashlib
from html.parser import HTMLParser
from io import BytesIO
import json
from pathlib import Path
import re
import time
from urllib.parse import urldefrag, urlsplit
from urllib.request import Request, urlopen


LIMIT = 1600
PROOF_WORDS = 22
BLOCKS = set("address article aside blockquote br caption dd div dl dt figcaption footer form h1 h2 h3 h4 h5 h6 header hr li main nav ol p pre section table td th tr ul".split())
VOID = set("area base br col embed hr img input keygen link meta param source track wbr".split())
HIDE = {"head", "ix:header", "ix:hidden", "noscript", "script", "style", "template"}
MONEY = re.compile(r"(?:\bUSD\s+|(?:US)?\$\s*)(\d[\d,]*(?:\.\d+)?)\s*(billions?|millions?|thousands?)?\b", re.IGNORECASE)
SCALE = {None: 1, "billion": 1_000_000_000, "million": 1_000_000, "thousand": 1_000}
SENTENCE = re.compile(r"(?<=[!?\.])\s+(?=[A-Z“(])")


def clean(value):
    return " ".join(value.split())


class VisibleBlocks(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.blocks = []
        self.pending = []
        self.hidden = []

    def boundary(self):
        value = clean("".join(self.pending))
        if value:
            self.blocks.append(value)
        self.pending.clear()

    def handle_starttag(self, tag, attrs):
        if self.hidden:
            if tag not in VOID:
                self.hidden.append(tag)
            return
        attrs = dict(attrs)
        style = re.sub(r"\s+", "", (attrs.get("style") or "").casefold())
        if tag in HIDE or "hidden" in attrs or "display:none" in style or "visibility:hidden" in style:
            if tag not in VOID:
                self.hidden.append(tag)
        elif tag in BLOCKS:
            self.boundary()

    def handle_endtag(self, tag):
        if self.hidden:
            if tag in self.hidden:
                index = len(self.hidden) - 1 - self.hidden[::-1].index(tag)
                del self.hidden[index:]
            return
        if tag in BLOCKS:
            self.boundary()

    def handle_data(self, data):
        if not self.hidden:
            self.pending.append(data)


def source_blocks(raw, source_url):
    target, fragment = urldefrag(source_url)
    if target.lower().endswith(".pdf"):
        import pdfplumber

        page = re.fullmatch(r"page=(\d+)", fragment)
        if not page:
            raise ValueError("PDF URL must have an explicit page fragment")
        with pdfplumber.open(BytesIO(raw)) as document:
            page_index = int(page[1]) - 1
            extracted = document.pages[page_index].extract_text(layout=True)
        return [clean(block) for block in re.split(r"\n[ \t]*\n", extracted) if clean(block)]

    page = VisibleBlocks()
    page.feed(raw.decode("utf-8-sig"))
    page.close()
    page.boundary()
    return page.blocks


def same_amount(match, amount):
    unit = match[2].casefold().removesuffix("s") if match[2] else None
    return Decimal(match[1].replace(",", "")) * SCALE[unit] == amount


def locate(blocks, row):
    amount = row["proposed"]["lower_usd"]
    if amount != row["proposed"]["upper_usd"]:
        raise ValueError("The fixed input contains a non-point proposal")
    frozen = [clean(piece).casefold() for piece in row["text"].split("[…]") if clean(piece)]
    money_fragments = [piece for piece in frozen
                       if any(same_amount(match, amount) for match in MONEY.finditer(piece))]
    if not money_fragments:
        raise ValueError("Frozen text has no proposal-sized amount anchor")
    candidates = []
    for index, block in enumerate(blocks):
        for match in MONEY.finditer(block):
            if not same_amount(match, amount):
                continue
            neighborhood = " ".join(blocks[max(0, index - 2):index + 3]).casefold()
            exact = max((len(fragment) for fragment in money_fragments
                         if fragment in block.casefold()), default=0)
            nearby = sum(len(fragment) for fragment in frozen if fragment in neighborhood)
            candidates.append(((exact, nearby, -index, -match.start()), index, match))
    if not candidates:
        raise ValueError("Proposal-sized amount not found in the primary source")
    score, index, match = max(candidates)
    return index, match, len(candidates), score[:2]


def reduce_block(block, target):
    spans = []
    start = 0
    for gap in SENTENCE.finditer(block):
        spans.append((start, gap.start()))
        start = gap.end()
    spans.append((start, len(block)))
    anchor = next(index for index, span in enumerate(spans) if span[0] <= target.start() < span[1])
    left, right = anchor, anchor
    if spans[right][1] - spans[left][0] > LIMIT:
        raise ValueError("The money sentence alone exceeds the length limit")
    while True:
        candidates = []
        if left > 0 and spans[right][1] - spans[left - 1][0] <= LIMIT:
            candidates.append((anchor - left + 1, 0, left - 1, right))
        if right + 1 < len(spans) and spans[right + 1][1] - spans[left][0] <= LIMIT:
            candidates.append((right - anchor + 1, 1, left, right + 1))
        if not candidates:
            break
        _, _, left, right = min(candidates)
    return block[spans[left][0]:spans[right][1]]


def excerpt_for(blocks, index, target):
    block = blocks[index]
    if len(block) > LIMIT:
        return reduce_block(block, target), [index + 1]
    if index and len(blocks[index - 1]) + 2 + len(block) <= LIMIT:
        return "\n\n".join(blocks[index - 1:index + 1]), [index, index + 1]
    return block, [index + 1]


def short_proof(block, target):
    words = list(re.finditer(r"\S+", block))
    first = next(i for i, word in enumerate(words) if word.end() > target.start())
    last = max(i for i, word in enumerate(words) if word.start() < target.end())
    start = max(0, first - (PROOF_WORDS - (last - first + 1)) * 2 // 3)
    end = min(len(words), start + PROOF_WORDS)
    start = max(0, end - PROOF_WORDS)
    return block[words[start].start():words[end - 1].end()]


def read_original(row, user_agent, cache):
    target, _ = urldefrag(row["url"])
    if urlsplit(target).scheme != "https" or urlsplit(target).hostname != "www.sec.gov":
        raise ValueError("Expected an original SEC archive URL")
    cache_path = cache / f"{row['id']}.body" if cache else None
    if cache_path and cache_path.exists():
        return cache_path.read_bytes()
    with urlopen(Request(target, headers={"User-Agent": user_agent, "Accept-Encoding": "identity"}), timeout=30) as response:
        raw = response.read()
    time.sleep(0.35)
    if cache_path:
        cache_path.write_bytes(raw)
    return raw


def write_json(path, value):
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("frozen", type=Path, help="Frozen source pack carrying exactly the original proposals")
    parser.add_argument("--output", type=Path, default=Path(__file__).resolve().parent)
    parser.add_argument("--cache", type=Path, help="Optional directory storing downloaded source bytes by frozen ID")
    parser.add_argument("--user-agent", required=True, help="Identifying contact for SEC requests")
    arguments = parser.parse_args()
    rows = json.loads(arguments.frozen.read_bytes())
    if not isinstance(rows, list) or not all(re.fullmatch(r"V\d{2}", row["id"]) for row in rows):
        raise ValueError("Expected the frozen conservative probe IDs")
    if len({row["id"] for row in rows}) != len(rows):
        raise ValueError("Frozen input IDs are not unique")
    arguments.output.mkdir(parents=True, exist_ok=True)
    if arguments.cache:
        arguments.cache.mkdir(parents=True, exist_ok=True)
    excerpts, proofs, coverage = [], [], []
    for row in rows:
        try:
            raw = read_original(row, arguments.user_agent, arguments.cache)
            blocks = source_blocks(raw, row["url"])
            index, target, candidates, alignment = locate(blocks, row)
            excerpt, block_numbers = excerpt_for(blocks, index, target)
            if len(excerpt) > LIMIT or target.group() not in excerpt:
                raise ValueError("Selected excerpt violates the length or anchor rule")
            excerpts.append({**row, "text": excerpt})
            proofs.append({"id": row["id"], "url": row["url"], "quote": short_proof(blocks[index], target)})
            coverage.append({
                "id": row["id"], "status": "covered", "url": row["url"],
                "source_sha256": hashlib.sha256(raw).hexdigest(),
                "source_bytes": len(raw), "one_based_text_blocks": block_numbers,
                "same_amount_occurrences": candidates,
                "exact_frozen_amount_fragment": bool(alignment[0]),
                "characters": len(excerpt),
                "full_event_name_visible": row["event"].casefold() in excerpt.casefold(),
            })
        except (OSError, ValueError, UnicodeError) as error:
            coverage.append({"id": row["id"], "status": "uncovered", "url": row["url"], "reason": str(error)})
    write_json(arguments.output / "continuous-source-pack.json", excerpts)
    write_json(arguments.output / "publication-proofs.json", proofs)
    write_json(arguments.output / "coverage.json", {
        "frozen_source_sha256": hashlib.sha256(arguments.frozen.read_bytes()).hexdigest(),
        "max_chars": LIMIT, "source_rows": coverage,
    })
    print(f"Recovered {len(excerpts)}/{len(rows)} exact source excerpts.")


if __name__ == "__main__":
    main()
