"""Food item ranking and sentiment aggregation for CompareBite."""

from __future__ import annotations

import re
from typing import Any

import pandas as pd

from src.comparison.review_evidence import parse_numeric_rating


def normalize_dish_name(name: str | None) -> str:
    """Normalize dish spelling (lowercase, collapse spaces, strip punctuation)."""
    if not name:
        return ""
    cleaned = re.sub(r"[^a-zA-Z0-9\s]", " ", str(name).lower())
    return re.sub(r"\s+", " ", cleaned).strip()


def rank_food_items(
    food_items_df: pd.DataFrame,
    reviews_df: pd.DataFrame | None = None,
    top_n: int = 10,
    reviews_by_rid: dict[str, list[dict[str, Any]]] | None = None,
) -> list[dict[str, Any]]:
    """Rank food items by mention frequency and analyze positive/negative sentiment."""
    if food_items_df is None or food_items_df.empty:
        return []

    valid = food_items_df[
        food_items_df["food_item"].notna()
        & (food_items_df["food_item"].astype(str).str.strip() != "")
    ].copy()
    if valid.empty:
        return []

    valid["norm_key"] = valid["food_item"].apply(normalize_dish_name)
    valid = valid[valid["norm_key"] != ""]
    if valid.empty:
        return []

    # Pre-index reviews by restaurant_id (only for relevant restaurants if not precomputed)
    if reviews_by_rid is None:
        reviews_by_rid = {}
        if reviews_df is not None and not reviews_df.empty:
            target_rids = set(valid["restaurant_id"].astype(str))
            sub_reviews = reviews_df[reviews_df["restaurant_id"].astype(str).isin(target_rids)]
            for rid, grp in sub_reviews.groupby("restaurant_id"):
                reviews_by_rid[str(rid)] = grp[["review_rating", "review_text"]].to_dict(orient="records")

    aggregated: list[dict[str, Any]] = []
    for (rid, norm_key), grp in valid.groupby(["restaurant_id", "norm_key"]):
        rid_str = str(rid)
        display_name = str(grp.iloc[0]["food_item"]).strip()
        rest_name = str(grp.iloc[0].get("restaurant_name") or "Unknown")
        location = grp.iloc[0].get("location")

        rest_reviews = reviews_by_rid.get(rid_str, [])
        matching_revs = [
            r for r in rest_reviews if norm_key in normalize_dish_name(r.get("review_text", ""))
        ]

        pos_count = 0
        neg_count = 0
        for r in matching_revs:
            score = parse_numeric_rating(r.get("review_rating"))
            if score is not None and score >= 3.5:
                pos_count += 1
            elif score is not None and score <= 2.5:
                neg_count += 1

        mention_count = max(len(matching_revs), len(grp))
        if pos_count > 0 and neg_count > 0:
            summary = f"Mixed feedback across {mention_count} mention(s) ({pos_count} positive, {neg_count} negative)."
        elif pos_count > 0:
            summary = f"Generally positive feedback across {mention_count} mention(s)."
        elif neg_count > 0:
            summary = f"Customer concerns noted across {mention_count} mention(s)."
        else:
            summary = f"Mentioned {mention_count} time(s) in dataset."

        aggregated.append(
            {
                "food_item": display_name,
                "restaurant_id": rid_str,
                "restaurant_name": rest_name,
                "location": None if pd.isna(location) else location,
                "mention_count": mention_count,
                "positive_feedback": pos_count,
                "negative_feedback": neg_count,
                "summary": summary,
            }
        )

    aggregated.sort(key=lambda x: (x["mention_count"], x["positive_feedback"]), reverse=True)
    ranked = aggregated[:top_n]
    for idx, item in enumerate(ranked, start=1):
        item["rank"] = idx
    return ranked
