"""Locality-based restaurant matching (dataset has no lat/lon coordinates)."""

from __future__ import annotations

import pandas as pd

from src.guardrails.location_privacy import sanitize_location_input


class LocationMatcher:
    """Matches restaurants by locality, city, or address in the cleaned dataset."""

    def __init__(self, restaurants_df: pd.DataFrame) -> None:
        self.df = restaurants_df

    def list_available_locations(self) -> list[str]:
        """Return sorted unique non-null localities in the dataset."""
        if "location" not in self.df.columns:
            return []
        locs = self.df["location"].dropna().astype(str).unique().tolist()
        return sorted(locs)

    def match_by_locality(self, query_location: str | None) -> pd.DataFrame:
        """Filter restaurants matching query_location across location, listed_in_city, or address."""
        cleaned = sanitize_location_input(query_location)
        if not cleaned:
            return self.df.iloc[0:0].copy()

        def _filter_term(term: str) -> pd.DataFrame:
            q = term.lower()
            mask = pd.Series(False, index=self.df.index)
            for col in ["location", "listed_in_city", "address"]:
                if col in self.df.columns:
                    mask = mask | self.df[col].fillna("").astype(str).str.lower().str.contains(q, regex=False)
            return self.df[mask].copy()

        matched = _filter_term(cleaned)
        if matched.empty and "," in cleaned:
            primary_area = cleaned.split(",")[0].strip()
            if primary_area:
                matched = _filter_term(primary_area)
        return matched
