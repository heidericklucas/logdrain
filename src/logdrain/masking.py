"""Deterministic masking of variable tokens before they reach the parse tree.

Replacing volatile values (timestamps, ids, ip addresses, numbers) with stable placeholders
keeps templates human-readable and stops the tree from exploding on high-cardinality fields.
Order matters: more specific patterns run before broader ones (e.g. IP before plain numbers).
"""

from __future__ import annotations

import re

_PATTERNS: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r"\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:?\d{2})?"), "<TS>"),
    (re.compile(r"\b[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}\b"), "<UUID>"),
    (re.compile(r"\b\d{1,3}(?:\.\d{1,3}){3}\b"), "<IP>"),
    (re.compile(r"\b0x[0-9a-fA-F]+\b"), "<HEX>"),
    (re.compile(r"\b[0-9a-fA-F]{12,}\b"), "<HEX>"),
    (re.compile(r"(?:/[\w.\-]+){2,}/?"), "<PATH>"),
    (re.compile(r"\b\d+\b"), "<NUM>"),
]


def mask(line: str) -> str:
    masked = line.strip()
    for pattern, replacement in _PATTERNS:
        masked = pattern.sub(replacement, masked)
    return masked
