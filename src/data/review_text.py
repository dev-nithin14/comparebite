"""Small, conservative cleanup for review text shown as evidence."""

from __future__ import annotations

import re
from typing import Any

_CONTROL_CHARS = re.compile(r"[\x00-\x1f\x7f-\x9f\ufffd]")
_REPEATED_FA_NOISE = re.compile(r"\b(?:f+a+\s+){2,}f+a+\b", re.IGNORECASE)
_STRETCHED_FA_NOISE = re.compile(r"\bf+a{2,}\b", re.IGNORECASE)
_FA_TOKEN = re.compile(r"\bfa\b(?:\s+fa\b)?", re.IGNORECASE)


def _normalize_fa(match: re.Match[str]) -> str:
    if match.group().lower().split() == ["fa", "fa"]:
        return "Fa Fa"
    return "for"


def clean_review_text(value: Any) -> str | None:
    """Remove rating boilerplate and obvious repeated filler without losing review evidence."""
    if value is None:
        return None

    text = str(value).strip()
    if not text or text.lower() in {"nan", "none", "null", "<na>"}:
        return None

    text = re.sub(r"^\s*RATED\b\s*", "", text, count=1, flags=re.IGNORECASE)
    text = _CONTROL_CHARS.sub(" ", text)
    text = _REPEATED_FA_NOISE.sub(" ", text)
    text = _STRETCHED_FA_NOISE.sub(" ", text)
    text = _FA_TOKEN.sub(_normalize_fa, text)
    text = re.sub(r"\s+([,.;!?])", r"\1", text)
    text = re.sub(r"\s+", " ", text).strip(" \t\r\n,;:")

    return text if any(character.isalnum() for character in text) else None
