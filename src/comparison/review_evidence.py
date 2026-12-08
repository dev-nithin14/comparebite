"""Review evidence helpers for drawback analysis."""

from __future__ import annotations

from typing import Any


def parse_numeric_rating(rating_str: str | None) -> float | None:
    """Extract numeric rating from strings like 'Rated 4.0'."""
    if not rating_str:
        return None
    cleaned = str(rating_str).replace("Rated", "").strip()
    try:
        return float(cleaned)
    except ValueError:
        return None


def partition_reviews_by_sentiment(
    reviews: list[dict[str, Any]],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Partition reviews into positive (>= 3.5) and negative/concern (<= 2.5) lists."""
    positive: list[dict[str, Any]] = []
    negative: list[dict[str, Any]] = []
    for rev in reviews:
        score = parse_numeric_rating(rev.get("review_rating"))
        if score is not None and score >= 3.5:
            positive.append(rev)
        elif score is not None and score <= 2.5:
            negative.append(rev)
    return positive, negative


def format_evidence_snippet(rev: dict[str, Any]) -> dict[str, Any]:
    """Format a review dict into a clean source evidence snippet."""
    return {
        "review_id": rev.get("review_id", ""),
        "review_rating": rev.get("review_rating", ""),
        "review_text": rev.get("review_text", ""),
    }
