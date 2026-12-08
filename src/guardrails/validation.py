"""Input validation, scope restriction, and prompt-injection protection."""

from __future__ import annotations

import re

INJECTION_PATTERNS = [
    r"ignore\s+(all\s+)?(previous|prior|above)\s+instructions",
    r"disregard\s+(all\s+)?(previous|prior|system)\s+rules",
    r"you\s+are\s+now\s+",
    r"system\s*:\s*",
    r"override\s+(system|rules|guardrails)",
]

SCOPE_KEYWORDS = {
    "restaurant",
    "restaurants",
    "food",
    "eat",
    "dining",
    "cafe",
    "breakfast",
    "lunch",
    "dinner",
    "compare",
    "comparison",
    "review",
    "reviews",
    "dish",
    "dishes",
    "cuisine",
    "ambience",
    "service",
    "value",
    "price",
    "cost",
    "location",
    "nearby",
    "leaderboard",
    "best",
    "recommend",
    "drawback",
    "drawbacks",
}


def detect_prompt_injection(text: str) -> bool:
    """Return True if text contains common prompt-injection patterns."""
    if not text:
        return False
    lowered = text.lower()
    return any(re.search(pattern, lowered) for pattern in INJECTION_PATTERNS)


def sanitize_untrusted_text(text: str) -> str:
    """Neutralize instruction-like patterns in untrusted user queries or reviews."""
    if not text:
        return ""
    cleaned = text
    for pattern in INJECTION_PATTERNS:
        cleaned = re.sub(pattern, "[filtered]", cleaned, flags=re.IGNORECASE)
    return cleaned.strip()


def is_in_scope(query: str) -> bool:
    """Check whether a user query is within CompareBite's restaurant/food domain."""
    if not query or not query.strip():
        return False
    tokens = set(re.findall(r"[a-zA-Z]+", query.lower()))
    return bool(tokens & SCOPE_KEYWORDS)


def validate_restaurant_exists(restaurant_name: str, known_names_normalized: set[str]) -> bool:
    """Verify that a restaurant name exists in the approved dataset."""
    if not restaurant_name:
        return False
    return restaurant_name.strip().lower() in known_names_normalized
