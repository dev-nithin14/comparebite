"""Location service for CompareBite discovery."""

from __future__ import annotations

from typing import Any

import pandas as pd

from src.guardrails.location_privacy import sanitize_location_input
from src.location.location_matcher import LocationMatcher

DISTANCE_UNAVAILABLE_NOTE = (
    "Exact distance calculation is unavailable because the dataset provides "
    "locality, city, and address fields without latitude/longitude coordinates. "
    "Showing locality-based matches."
)


class LocationService:
    """Provides privacy-preserving, locality-based restaurant discovery."""

    def __init__(self, restaurants_df: pd.DataFrame) -> None:
        self.matcher = LocationMatcher(restaurants_df)

    def discover_by_location(
        self,
        manual_location: str | None = None,
        cuisines: str | None = None,
        max_cost: float | None = None,
        top_n: int = 10,
    ) -> dict[str, Any]:
        """Discover restaurants by locality and optional structured filters."""
        loc = sanitize_location_input(manual_location)
        if not loc:
            return {
                "location": None,
                "distance_available": False,
                "note": "Please provide a locality/area name or grant location permission.",
                "restaurants": [],
            }

        matched = self.matcher.match_by_locality(loc)
        if cuisines:
            c_q = cuisines.strip().lower()
            matched = matched[
                matched["cuisines"].fillna("").astype(str).str.lower().str.contains(c_q, regex=False)
            ]
        if max_cost is not None and "approx_cost_for_two" in matched.columns:
            matched = matched[
                matched["approx_cost_for_two"].notna() & (matched["approx_cost_for_two"] <= max_cost)
            ]

        if matched.empty:
            return {
                "location": loc,
                "distance_available": False,
                "note": f"No restaurants found in the dataset matching '{loc}'.",
                "restaurants": [],
            }

        ranked = matched.sort_values(
            by=["rate", "votes"],
            ascending=[False, False],
            na_position="last",
        ).head(top_n)

        cols = [
            "restaurant_id",
            "name",
            "location",
            "cuisines",
            "rest_type",
            "rate",
            "votes",
            "approx_cost_for_two",
        ]
        available_cols = [c for c in cols if c in ranked.columns]
        records = ranked[available_cols].where(pd.notna(ranked[available_cols]), None).to_dict(orient="records")

        return {
            "location": loc,
            "distance_available": False,
            "note": DISTANCE_UNAVAILABLE_NOTE,
            "restaurants": records,
        }
