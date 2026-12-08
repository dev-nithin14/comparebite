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

    review_positions_by_rid: dict[str, Any] | None = None
    if reviews_by_rid is None:
        if reviews_df is not None and not reviews_df.empty:
            restaurant_ids = reviews_df["restaurant_id"].astype(str)
            review_positions_by_rid = {
                str(rid): positions
                for rid, positions in reviews_df.groupby(restaurant_ids, sort=False).indices.items()
            }

    aggregated: list[dict[str, Any]] = []
    for (rid, norm_key), grp in valid.groupby(["restaurant_id", "norm_key"]):
        rid_str = str(rid)
        display_name = str(grp.iloc[0]["food_item"]).strip()
        rest_name = str(grp.iloc[0].get("restaurant_name") or "Unknown")
        location = grp.iloc[0].get("location")

        pos_count = 0
        neg_count = 0
        matching_count = 0
        if reviews_by_rid is not None:
            matching_reviews = [
                review
                for review in reviews_by_rid.get(rid_str, [])
                if norm_key in normalize_dish_name(review.get("review_text", ""))
            ]
            matching_count = len(matching_reviews)
            review_values = (
                (review.get("review_rating") for review in matching_reviews)
            )
        elif review_positions_by_rid is not None and reviews_df is not None:
            positions = review_positions_by_rid.get(rid_str)
            if positions is not None:
                matching_ratings = [
                    rating
                    for rating, text in reviews_df.iloc[positions][
                        ["review_rating", "review_text"]
                    ].itertuples(index=False, name=None)
                    if norm_key in normalize_dish_name(text)
                ]
                matching_count = len(matching_ratings)
                review_values = iter(matching_ratings)
            else:
                review_values = iter(())
        else:
            review_values = iter(())

        for rating in review_values:
            score = parse_numeric_rating(rating)
            if score is not None and score >= 3.5:
                pos_count += 1
            elif score is not None and score <= 2.5:
                neg_count += 1

        mention_count = max(matching_count, len(grp))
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
