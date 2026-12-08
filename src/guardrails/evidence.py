"""Evidence validation and accuracy guardrails."""

from __future__ import annotations

from typing import Any

MIN_REVIEWS_FOR_COMPARISON = 3
INSUFFICIENT_WINNER_MSG = "There is not enough reliable review evidence to declare a winner."
INSUFFICIENT_DIMENSION_MSG = "Insufficient evidence"


def check_sufficient_reviews(
    reviews: list[dict[str, Any]],
    min_count: int = MIN_REVIEWS_FOR_COMPARISON,
) -> tuple[bool, str | None]:
    """Check if a restaurant has enough reviews for a reliable comparison."""
    if len(reviews) < min_count:
        return False, INSUFFICIENT_WINNER_MSG
    return True, None


def has_dimension_evidence(reviews: list[dict[str, Any]], keywords: list[str]) -> bool:
    """Return True if at least one review mentions any keyword for the dimension."""
    if not reviews:
        return False
    lowered_kws = [k.lower() for k in keywords]
    for rev in reviews:
        text = str(rev.get("review_text", "")).lower()
        if any(kw in text for kw in lowered_kws):
            return True
    return False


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
