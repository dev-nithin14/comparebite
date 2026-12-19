"""Evidence validation and accuracy guardrails."""

from __future__ import annotations

import re
from typing import Any

MIN_REVIEWS_FOR_COMPARISON = 3
INSUFFICIENT_WINNER_MSG = "There is not enough reliable review evidence to declare a winner."
INSUFFICIENT_DIMENSION_MSG = "Insufficient evidence"

DIMENSION_EVIDENCE_CUES: dict[str, tuple[str, ...]] = {
    "food": (
        "food quality",
        "dish quality",
        "good food",
        "great food",
        "dosa",
        "coffee",
        "tea",
        "biryani",
        "taste",
        "tastes",
        "tasted",
        "flavour",
        "flavor",
        "tasty",
        "fresh",
        "delicious",
        "cold",
        "bland",
        "spicy",
        "undercooked",
        "overcooked",
        "food was good",
        "food is good",
        # Explicit food mentions in combined complaints and ordinary word forms.
        "food service is worst",
    ),
    "service": (
        "service",
        "staff",
        "waiter",
        "waitress",
        "hospitality",
        "attentive",
        "rude",
        "wait time",
        "waiting time",
    ),
    "ambience": (
        "ambience",
        "atmosphere",
        "seating",
        "decor",
        "crowd",
        "crowded",
        "noise",
        "noisy",
        "cramped",
        "spacious",
        "comfortable seating",
        "no seating",
    ),
    "value": (
        "value for money",
        "price",
        "prices",
        "priced",
        "cost",
        "costs",
        "expensive",
        "overpriced",
        "cheap",
        "affordable",
        "portion size",
        "worth the price",
        "worth the money",
        "easy on the pocket",
        "pay too much",
    ),
}


def normalize_evidence_text(text: str) -> str:
    """Normalize text for exact duplicate checks and phrase matching."""
    return " ".join(re.sub(r"[^\w]+", " ", text.casefold()).split())


def review_supports_dimension(review: dict[str, Any], dimension: str) -> bool:
    """Check whether one review contains an explicit cue for a comparison dimension."""
    cues = DIMENSION_EVIDENCE_CUES.get(dimension.lower().strip())
    if not cues:
        return False
    text = f" {normalize_evidence_text(str(review.get('review_text', '')))} "
    return any(f" {normalize_evidence_text(cue)} " in text for cue in cues)


def filter_reviews_by_dimension(
    reviews: list[dict[str, Any]],
    dimension: str,
) -> list[dict[str, Any]]:
    """Keep only reviews that independently support the requested dimension."""
    return [review for review in reviews if review_supports_dimension(review, dimension)]


def check_sufficient_reviews(
    reviews: list[dict[str, Any]],
    min_count: int = MIN_REVIEWS_FOR_COMPARISON,
) -> tuple[bool, str | None]:
    """Check if a restaurant has enough reviews for a reliable comparison."""
    if len(reviews) < min_count:
        return False, INSUFFICIENT_WINNER_MSG
    return True, None


def has_dimension_evidence(reviews: list[dict[str, Any]], dimension: str) -> bool:
    """Return True when at least one review independently supports a known dimension."""
    return any(review_supports_dimension(review, dimension) for review in reviews)


def format_drawback_claim(claim: str) -> str:
    """Frame drawback statements as customer-reported experiences, not verified facts."""
    cleaned = claim.strip()
    if not cleaned:
        return "Insufficient negative review evidence."
    if cleaned.lower().startswith("customers reported"):
        return cleaned
    return f"Customers reported: {cleaned}"


def leaderboard_accuracy_note() -> str:
    """Clarify that food leaderboard rankings reflect dataset mentions, not actual sales."""
    return "Ranked by dataset dish mentions and associated ratings (not actual sales volume)."
