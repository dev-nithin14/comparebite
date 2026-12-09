"""Locality-based restaurant matching (dataset has no lat/lon coordinates)."""

from __future__ import annotations

import pandas as pd

from src.guardrails.location_privacy import sanitize_location_input


class LocationMatcher:
    """Matches exact locality/city values before falling back to address text."""

    def __init__(self, restaurants_df: pd.DataFrame) -> None:
        self.df = restaurants_df

    def list_available_locations(self) -> list[str]:
        """Return unique dataset localities and recognized city aliases."""
        locations: set[str] = set()
        for column in ("location", "listed_in_city"):
            if column in self.df.columns:
                locations.update(
                    value.strip()
                    for value in self.df[column].dropna().astype(str)
                    if value.strip()
                )
        if "city_aliases" in self.df.columns:
            for value in self.df["city_aliases"].dropna().astype(str):
                locations.update(
                    alias.strip()
                    for alias in value.split(";")
                    if alias.strip()
                )
        return sorted(locations)

    def match_by_locality(self, query_location: str | None) -> pd.DataFrame:
        """Filter restaurants matching query_location across location, listed_in_city, or address."""
        cleaned = sanitize_location_input(query_location)
        if not cleaned:
            return self.df.iloc[0:0].copy()

        def _filter_term(term: str) -> pd.DataFrame:
            q = term.strip().lower()
            if q in {"mysore", "mysuru"}:
                mask = pd.Series(False, index=self.df.index)
                if "listed_in_city" in self.df.columns:
                    city_names = self.df["listed_in_city"].fillna("").astype(str).str.strip().str.lower()
                    mask = mask | city_names.isin({"mysore", "mysuru"})
                if "city_aliases" in self.df.columns:
                    aliases = self.df["city_aliases"].fillna("").astype(str)
                    mask = mask | aliases.str.lower().str.contains(
                        r"(?:^|;)\s*(?:mysore|mysuru)\s*(?:;|$)",
                        regex=True,
                    )
                return self.df[mask].copy()

            exact_mask = pd.Series(False, index=self.df.index)
            for col in ("location", "listed_in_city"):
                if col in self.df.columns:
                    values = self.df[col].fillna("").astype(str).str.strip().str.lower()
                    exact_mask |= values.eq(q)
            if exact_mask.any():
                return self.df[exact_mask].copy()

            if "address" in self.df.columns:
                address_matches = self.df["address"].fillna("").astype(str).str.lower().str.contains(
                    q,
                    regex=False,
                )
                return self.df[address_matches].copy()
            return self.df.iloc[0:0].copy()

        matched = _filter_term(cleaned)
        if matched.empty and "," in cleaned:
            primary_area = cleaned.split(",")[0].strip()
            if primary_area:
                matched = _filter_term(primary_area)
        return matched
