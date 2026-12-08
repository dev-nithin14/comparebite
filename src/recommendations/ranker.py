"""Transparent restaurant ranking engine for CompareBite."""

from __future__ import annotations

import math
from typing import Any

import pandas as pd


def compute_recommendation_score(
    row: pd.Series,
    review_count: int = 0,
    target_location: str | None = None,
    target_cuisine: str | None = None,
    max_budget: float | None = None,
) -> tuple[float, list[str]]:
    """Compute a transparent, confidence-adjusted score and explanation reasons."""
    reasons: list[str] = []
    score = 0.0
    source = row.get("data_source")
    listings_only = isinstance(source, str) and source == "OpenStreetMap"

    # 1. Rating + review-count confidence (prevents 1-review 5.0 from beating 4.5 with 200 reviews)
    rate = row.get("rate")
    votes_value = row.get("votes")
    votes = int(votes_value) if pd.notna(votes_value) else 0
    effective_count = max(review_count, min(votes, 20))
    confidence = math.log1p(effective_count) / math.log1p(25)  # 0.0 to ~1.0+
    confidence = min(1.0, confidence)

    if pd.notna(rate):
        rating_component = float(rate) * (0.4 + 0.6 * confidence)
        score += rating_component
        reasons.append(f"Rating {float(rate):.1f}/5 ({votes} votes, {review_count} reviews)")
    elif listings_only:
        reasons.append("OpenStreetMap listing only; no rating or review data supplied")
    else:
        reasons.append("Unrated in dataset")

    # 2. Location match bonus
    if target_location and str(row.get("location") or "").lower() == target_location.strip().lower():
        score += 1.0
        reasons.append(f"Exact locality match ({row.get('location')})")
    elif target_location and row.get("location"):
        score += 0.5
        reasons.append(f"Area match ({row.get('location')})")

    # 3. Cuisine match bonus
    if target_cuisine and target_cuisine.strip().lower() in str(row.get("cuisines") or "").lower():
        score += 0.75
        reasons.append(f"Matches cuisine ({target_cuisine})")

    # 4. Budget fit bonus
    cost = row.get("approx_cost_for_two")
    if max_budget is not None and pd.notna(cost) and float(cost) <= max_budget:
        score += 0.5
        reasons.append(f"Within budget (₹{int(float(cost))} for two)")

    if review_count < 3 and not listings_only:
        reasons.append("Low review count (limited written evidence)")

    return round(score, 4), reasons


def rank_restaurants(
    df: pd.DataFrame,
    review_counts: dict[str, int] | None = None,
    target_location: str | None = None,
    target_cuisine: str | None = None,
    max_budget: float | None = None,
    top_n: int = 10,
) -> list[dict[str, Any]]:
    """Rank restaurants deterministically and return records with recommendation reasons."""
    if df.empty:
        return []

    counts = review_counts or {}
    scored_rows: list[dict[str, Any]] = []

    for _, row in df.iterrows():
        rid = str(row["restaurant_id"])
        rcount = counts.get(rid, 0)
        votes_value = row.get("votes")
        votes = int(votes_value) if pd.notna(votes_value) else 0
        score, reasons = compute_recommendation_score(
            row=row,
            review_count=rcount,
            target_location=target_location,
            target_cuisine=target_cuisine,
            max_budget=max_budget,
        )
        scored_rows.append(
            {
                "restaurant_id": rid,
                "name": row.get("name"),
                "location": row.get("location"),
                "cuisines": row.get("cuisines"),
                "rest_type": row.get("rest_type"),
                "rate": None if pd.isna(row.get("rate")) else float(row.get("rate")),
                "votes": None if pd.isna(votes_value) else votes,
                "review_count": rcount,
                "approx_cost_for_two": (
                    None
                    if pd.isna(row.get("approx_cost_for_two"))
                    else float(row.get("approx_cost_for_two"))
                ),
                "data_source": row.get("data_source"),
                "source_url": row.get("source_url"),
                "score": score,
                "recommendation_reason": "; ".join(reasons),
            }
        )

    scored_rows.sort(key=lambda x: (x["score"], x["votes"] or 0), reverse=True)
    return scored_rows[:top_n]
