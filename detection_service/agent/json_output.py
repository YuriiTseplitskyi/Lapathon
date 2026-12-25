from __future__ import annotations

import json
import re
from collections.abc import Iterator
from typing import Any

_FENCED_BLOCK = re.compile(r"```(?:json)?\s*(\{.*?\})\s*```", re.DOTALL)


def _balanced_objects(text: str) -> Iterator[str]:
    """Yield every top-level {...} of the text; braces inside JSON strings do not count."""
    depth = 0
    start = 0
    in_string = False
    escaped = False
    for i, char in enumerate(text):
        if in_string:
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == '"':
                in_string = False
        elif char == '"' and depth:
            in_string = True
        elif char == "{":
            if depth == 0:
                start = i
            depth += 1
        elif char == "}" and depth:
            depth -= 1
            if depth == 0:
                yield text[start:i + 1]


def iter_json_objects(text: str) -> Iterator[dict[str, Any]]:
    """
    Yield the JSON objects of an LLM answer: fenced code blocks first, then bare {...}.

    A cut-off or invalid object is skipped as a whole. Its valid inner parts are never
    returned, so a truncated answer cannot pass for a short complete one.
    """
    candidates = [m.group(1) for m in _FENCED_BLOCK.finditer(text)]
    candidates.extend(_balanced_objects(text))
    for candidate in candidates:
        try:
            parsed = json.loads(candidate)
        except json.JSONDecodeError:
            continue
        if isinstance(parsed, dict):
            yield parsed


def parse_json_from_text(text: str) -> dict[str, Any]:
    """Return the first JSON object of an LLM answer, or raise ValueError."""
    for parsed in iter_json_objects(text):
        return parsed
    raise ValueError("No valid JSON object found in text")
