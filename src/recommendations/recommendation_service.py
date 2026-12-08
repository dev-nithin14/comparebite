"""End-to-end restaurant recommendation service for CompareBite."""

from __future__ import annotations

from typing import Any

import pandas as pd

from src.location.location_matcher import LocationMatcher
from src.recommendations.preference_filter import filter_by_preferences
from src.recommendations.ranker import rank_restaurants


class RecommendationService:
    """Combines location matching, preference filtering, and transparent ranking."""

    def __init__(
        self,
        restaurants_df: pd.DataFrame,
        reviews_df: pd.DataFrame | None = None,
        food_items_df: pd.DataFrame | None = None,
    ) -> None:
        self.restaurants_df = restaurants_df
        self.food_items_df = food_items_df
        self.location_matcher = LocationMatcher(restaurants_df)
        self.review_counts: dict[str, int] = {}
        if reviews_df is not None and not reviews_df.empty:
            self.review_counts = (
                reviews_df.groupby("restaurant_id").size().astype(int).to_dict()
            )

    def recommend(
        self,
        location: str | None = None,
        dietary_preference: str | None = None,
        cuisine: str | None = None,
        meal_type: str | None = None,
        food_item: str | None = None,
        max_budget: float | None = None,
        top_n: int = 10,
    ) -> dict[str, Any]:
        """Return ranked restaurant recommendations with explanations."""
        if location and location.strip():
            candidates = self.location_matcher.match_by_locality(location)
        else:
            candidates = self.restaurants_df.copy()

        if candidates.empty:
            return {
                "count": 0,
                "note": f"No matching restaurants found for location '{location}'.",
                "recommendations": [],
            }

        filtered = filter_by_preferences(
            restaurants_df=candidates,
            food_items_df=self.food_items_df,
            dietary_preference=dietary_preference,
            cuisine=cuisine,
            meal_type=meal_type,
            food_item=food_item,
            max_budget=max_budget,
        )

        if filtered.empty:
            return {
                "count": 0,
                "note": "No restaurants matched all selected preferences.",
                "recommendations": [],
            }

        ranked = rank_restaurants(
            df=filtered,
            review_counts=self.review_counts,
            target_location=location,
            target_cuisine=cuisine,
            max_budget=max_budget,
            top_n=top_n,
        )

        return {
            "count": len(ranked),
            "note": "Ranked using rating, review-count confidence, and preference match.",
            "recommendations": ranked,
        }
