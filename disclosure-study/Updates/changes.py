"""Compare source blocks from adjacent primary filings without inferring revisions."""

from collections import defaultdict
from dataclasses import dataclass
from decimal import Decimal
import re


NUMBER = r"(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?(?!\d|[.,]\d)"
SCALE = r"(?:thousand|million|billion|trillion|bn|mn|mm|m|k)\b"
CURRENCY = r"(?:US\s*\$|\$|USD\s+)"
MONEY = re.compile(
    rf"(?<!\w){CURRENCY}\s*(?:[+−-]\s*)?(?P<low>{NUMBER})(?:\s*{SCALE})?"
    rf"(?:\s*(?:to\b|[–—-])\s*(?:{CURRENCY}\s*)?(?P<high>{NUMBER})(?:\s*{SCALE})?)?(?!\w)",
    re.IGNORECASE,
)
PERCENT = re.compile(
    rf"(?<![\w$.,])(?P<value>{NUMBER})\s*(?:%|percent(?:age points)?\b|basis points?\b|bps\b)",
    re.IGNORECASE,
)
OPERATIONS = re.compile(
    rf"(?<![\w$.,])(?P<value>{NUMBER})(?:\s+{SCALE})?\s+"
    r"(?:customers?\s+(?:(?:were|was)\s+)?(?:without power|affected|impacted)\b|"
    r"operating days\s+(?:(?:were|was)\s+)?lost\b|homes\s+(?:(?:were|was)\s+)?delayed\b)",
    re.IGNORECASE,
)
PATTERNS = ((MONEY, ("low", "high")), (PERCENT, ("value",)), (OPERATIONS, ("value",)))
WHITESPACE = re.compile(r"\s+")


@dataclass(frozen=True)
class Number:
    start: int
    end: int
    value: Decimal


def normalized(text):
    """Normalize whitespace only. Maintain punctuation, units, qualifiers and case."""
    return WHITESPACE.sub(" ", text).strip()


def number_frame(text):
    """Mask only supported digits, retaining their exact surrounding language."""
    if "\x00" in text:
        return None, []
    numbers = []
    for pattern, groups in PATTERNS:
        for match in pattern.finditer(text):
            for group in groups:
                digits = match[group]
                if digits is not None:
                    numbers.append(Number(*match.span(group), Decimal(digits.replace(",", ""))))
    numbers.sort(key=lambda number: number.start)
    if not numbers:
        return None, []
    pieces = []
    start = 0
    for number in numbers:
        if number.start < start:
            return None, []
        pieces.append(text[start:number.start])
        start = number.end
    pieces.append(text[start:])
    return normalized("\x00".join(pieces)), numbers


def span(index, text, start=0, end=None):
    stop = len(text) if end is None else end
    return {"block_index": index, "start": start, "end": stop, "text": text[start:stop]}


def record(kind, reason, current, previous=None, changes=None):
    return {"type": kind, "reason": reason, "current": current, "previous": previous,
            "number_changes": [] if changes is None else changes}


def compare_blocks(previous: list[str] | None, current: list[str]) -> list[dict]:
    """Return one textual comparison for each current block, in source order.

    Offset fields are zero-based, end-exclusive character offsets into the indexed
    block. A number change requires a unique earlier and current frame with the
    same wording and unit around the supported numbers. Report acceptance and
    chronology are supplied by the caller. Missing blocks do not imply a reversal.
    """
    if previous is None:
        return [record("first_seen", "first_observed_report", span(i, text)) for i, text in enumerate(current)]

    exact_previous = {}
    previous_frames = defaultdict(list)
    for i, text in enumerate(previous):
        exact_previous.setdefault(normalized(text), i)
        frame, numbers = number_frame(text)
        if frame is not None:
            previous_frames[frame].append((i, numbers))

    current_frames = [number_frame(text) for text in current]
    frame_counts = defaultdict(int)
    for frame, _ in current_frames:
        frame_counts[frame] += 1

    results = []
    for i, text in enumerate(current):
        here = span(i, text)
        literal = normalized(text)
        if literal in exact_previous:
            old_index = exact_previous[literal]
            results.append(record("repeated_text", "same_text_after_whitespace", here, span(old_index, previous[old_index])))
            continue

        frame, numbers = current_frames[i]
        candidates = previous_frames.get(frame, [])
        if not candidates:
            results.append(record("new_text", "no_compatible_number_frame", here))
            continue
        if len(candidates) != 1 or frame_counts[frame] != 1:
            results.append(record("new_text", "ambiguous_number_frame", here))
            continue

        old_index, old_numbers = candidates[0]
        old_text = previous[old_index]
        changed = [
            {"previous": span(old_index, old_text, old.start, old.end),
             "current": span(i, text, new.start, new.end)}
            for old, new in zip(old_numbers, numbers, strict=True) if old.value != new.value
        ]
        if changed:
            results.append(record("number_changed", "same_wording_and_units", here, span(old_index, old_text), changed))
        else:
            results.append(record("new_text", "different_numeric_format_same_values", here))
    return results
