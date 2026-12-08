"""Food leaderboard service for CompareBite."""

from __future__ import annotations

from typing import Any

import pandas as pd

from src.guardrails.evidence import leaderboard_accuracy_note
from src.leaderboard.item_ranker import rank_food_items


class LeaderboardService:
    """Builds the 'Most Mentioned Food Items' leaderboard from dataset evidence."""

    def __init__(
        self,
        food_items_df: pd.DataFrame,
        reviews_df: pd.DataFrame | None = None,
        reviews_by_rid: dict[str, list[dict[str, Any]]] | None = None,
    ) -> None:
        self.food_items_df = food_items_df
        self.reviews_df = reviews_df
        self._reviews_by_rid = reviews_by_rid
        if self._reviews_by_rid is None and reviews_df is not None and not reviews_df.empty:
            self._reviews_by_rid = {
                str(rid): grp[["review_rating", "review_text"]].to_dict(orient="records")
                for rid, grp in reviews_df.groupby("restaurant_id")
            }

    def get_leaderboard(
        self,
        location: str | None = None,
        restaurant_id: str | None = None,
        top_n: int = 10,
    ) -> dict[str, Any]:
        """Return ranked food items filtered by location or restaurant_id."""
        df = self.food_items_df.copy() if self.food_items_df is not None else pd.DataFrame()
        if not df.empty and location and location.strip():
            lq = location.strip().lower()
            df = df[df["location"].fillna("").astype(str).str.lower().str.contains(lq, regex=False)]
        if not df.empty and restaurant_id and restaurant_id.strip():
            df = df[df["restaurant_id"].astype(str) == restaurant_id.strip()]

        items = rank_food_items(
            df,
            self.reviews_df,
            top_n=top_n,
            reviews_by_rid=self._reviews_by_rid,
        )
        return {
            "title": "Most Mentioned Food Items",
            "accuracy_note": leaderboard_accuracy_note(),
            "count": len(items),
            "items": items,
        }
