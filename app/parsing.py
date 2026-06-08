"""Pure, dependency-free helpers for qwendesk.

This module deliberately imports nothing beyond the Python standard library so
that the parsing/ID logic can be unit-tested without installing FastAPI,
Pydantic, or the Alibaba Cloud SDKs. ``app.qwen`` and ``app.store`` re-use these
functions instead of duplicating them.
"""
from __future__ import annotations

import re
from typing import Optional

_FENCED_JSON = re.compile(r"```(?:json)?\s*(\{.*?\})\s*```", re.DOTALL)


def _scan_balanced_object(text: str, start: int) -> Optional[str]:
    """Return the balanced ``{...}`` object beginning at ``start``.

    The scan is *string-aware*: braces and escapes that appear inside a JSON
    string literal are ignored, so a value such as ``"use the } symbol"`` no
    longer terminates the object early. Returns ``None`` if the object never
    closes.
    """
    depth = 0
    in_string = False
    escaped = False
    for i in range(start, len(text)):
        ch = text[i]
        if in_string:
            if escaped:
                escaped = False
            elif ch == "\\":
                escaped = True
            elif ch == '"':
                in_string = False
            continue
        if ch == '"':
            in_string = True
        elif ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                return text[start : i + 1]
    return None


def extract_json(text: str) -> Optional[str]:
    """Pull the first JSON object out of a model response (fenced or bare).

    Handles three shapes Qwen tends to emit:

    * a fenced ```` ```json … ``` ```` block,
    * a bare object optionally surrounded by prose, and
    * an object whose string values themselves contain ``{`` or ``}``.

    Returns the raw JSON substring, or ``None`` when no object is present.
    """
    if not text:
        return None
    fenced = _FENCED_JSON.search(text)
    if fenced:
        return fenced.group(1)
    start = text.find("{")
    if start == -1:
        return None
    return _scan_balanced_object(text, start)


def one_of(value: object, allowed: tuple[str, ...], default: str) -> str:
    """Normalise ``value`` to a member of ``allowed`` (lowercased), else ``default``."""
    if isinstance(value, str):
        candidate = value.strip().lower()
        if candidate in allowed:
            return candidate
    return default


def make_ticket_id(ts_ms: int, suffix: str) -> str:
    """Inverse-timestamp id so that ascending key order is newest-first.

    A larger ``ts_ms`` produces a lexicographically *smaller* id, which means a
    forward Tablestore range scan returns the most recent tickets first without
    needing a secondary index.
    """
    inv = 9_999_999_999_999 - int(ts_ms)
    return f"{inv:013d}-{suffix}"
