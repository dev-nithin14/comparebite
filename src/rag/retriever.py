"""Metadata-filtered semantic review retriever for CompareBite."""

from __future__ import annotations

import re
from typing import TYPE_CHECKING, Any

import pandas as pd

from src.data.review_text import clean_review_text

if TYPE_CHECKING:
    from src.rag.vector_store import ReviewVectorStore

ASPECT_QUERIES: dict[str, str] = {
    "food": "food quality, taste, freshness, flavour, delicious, bland",
    "service": "service, staff behaviour, waiter, slow, fast, hospitality",
    "ambience": "ambience, atmosphere, seating, decor, crowd, noise",
    "value": "value for money, price, expensive, affordable, portion size",
    "hygiene": "hygiene, cleanliness, clean, dirty, sanitation, stale",
}


class ReviewRetriever:
    """Retrieves restaurant-specific review evidence from ChromaDB with keyword fallback."""

    def __init__(
        self,
        vector_store: ReviewVectorStore | None = None,
        reviews_df: pd.DataFrame | None = None,
    ) -> None:
        self.vector_store = vector_store
        self._reviews_df = reviews_df
        self._review_positions_by_rid: dict[str, Any] = {}
        if reviews_df is not None and not reviews_df.empty:
            restaurant_ids = reviews_df["restaurant_id"].astype(str)
            self._review_positions_by_rid = {
                str(rid): positions
                for rid, positions in reviews_df.groupby(restaurant_ids, sort=False).indices.items()
            }

    @staticmethod
    def _value_as_text(value: Any) -> str:
        return "" if pd.isna(value) else str(value)

    def _keyword_retrieve(
        self,
        restaurant_id: str,
        query: str,
        top_k: int = 5,
    ) -> list[dict[str, Any]]:
        """Retrieve relevant reviews for a single restaurant from structured_reviews."""
        positions = self._review_positions_by_rid.get(str(restaurant_id))
        if positions is None or self._reviews_df is None:
            return []

        records = self._reviews_df.iloc[positions].to_dict(orient="records")
        terms = [t for t in re.findall(r"[a-zA-Z0-9]+", query.lower()) if len(t) > 2]
        scored: list[tuple[int, dict[str, Any], str]] = []
        for rec in records:
            text = clean_review_text(rec.get("review_text"))
            if text is None:
                continue
            lowered = text.lower()
            hits = sum(1 for t in terms if t in lowered)
            if hits:
                scored.append((hits, rec, text))

        scored.sort(key=lambda x: x[0], reverse=True)
        selected = scored[:top_k]

        return [
            {
                "chunk_id": self._value_as_text(rec.get("source_record_id")),
                "review_id": self._value_as_text(rec.get("source_record_id")),
                "restaurant_id": self._value_as_text(rec.get("restaurant_id")),
                "restaurant_name": self._value_as_text(rec.get("restaurant_name")),
                "review_text": text,
                "review_rating": self._value_as_text(rec.get("review_rating")),
                "location": self._value_as_text(rec.get("location")),
                "cuisines": self._value_as_text(rec.get("cuisines")),
                "distance": None,
                "retrieval_mode": "keyword_fallback",
            }
            for _, rec, text in selected
            if str(rec.get("restaurant_id", "")) == str(restaurant_id)
        ]

    def retrieve_for_restaurant(
        self,
        restaurant_id: str,
        query: str,
        top_k: int = 5,
    ) -> list[dict[str, Any]]:
        """Retrieve top-k reviews strictly belonging to restaurant_id."""
        if not restaurant_id or not query.strip():
            return []

        raw_results: list[dict[str, Any]] = []
        if self.vector_store is not None:
            try:
                raw_results = self.vector_store.query_restaurant_reviews(
                    restaurant_id=restaurant_id,
                    query=query,
                    top_k=top_k,
                )
            except Exception:
                raw_results = []

        formatted: list[dict[str, Any]] = []
        for item in raw_results:
            meta = item.get("metadata", {})
            # Defensive check: never return a review from another restaurant
            if meta.get("restaurant_id") != restaurant_id:
                continue
            review_text = clean_review_text(item.get("review_text"))
            if review_text is None:
                continue
            formatted.append(
                {
                    "chunk_id": item["chunk_id"],
                    "review_id": meta.get("review_id", ""),
                    "restaurant_id": meta.get("restaurant_id", ""),
                    "restaurant_name": meta.get("restaurant_name", ""),
                    "review_text": review_text,
                    "review_rating": meta.get("review_rating", ""),
                    "location": meta.get("location", ""),
                    "cuisines": meta.get("cuisines", ""),
                    "distance": item.get("distance"),
                    "retrieval_mode": "semantic_vector",
                }
            )
        if not formatted and self._review_positions_by_rid:
            return self._keyword_retrieve(restaurant_id, query, top_k=top_k)
        return formatted

    def retrieve_aspect_reviews(
        self,
        restaurant_id: str,
        aspect: str,
        top_k: int = 4,
    ) -> list[dict[str, Any]]:
        """Retrieve reviews for a specific dining aspect (food, service, ambience, value, hygiene)."""
        aspect_key = aspect.lower().strip()
        query = ASPECT_QUERIES.get(aspect_key, aspect)
        return self.retrieve_for_restaurant(
            restaurant_id=restaurant_id,
            query=query,
            top_k=top_k,
        )

    def retrieve_food_item_reviews(
        self,
        restaurant_id: str,
        dish_name: str,
        top_k: int = 4,
    ) -> list[dict[str, Any]]:
        """Retrieve reviews mentioning or relevant to a specific dish."""
        if not dish_name.strip():
            return []
        query = f"{dish_name.strip()} taste, quality, portion"
        return self.retrieve_for_restaurant(
            restaurant_id=restaurant_id,
            query=query,
            top_k=top_k,
        )

    def retrieve_for_comparison(
        self,
        restaurant_id_a: str,
        restaurant_id_b: str,
        query: str = "food quality, service, ambience, value for money",
        top_k: int = 5,
    ) -> dict[str, list[dict[str, Any]]]:
        """Retrieve isolated review sets for two restaurants."""
        return {
            "restaurant_a": self.retrieve_for_restaurant(restaurant_id_a, query, top_k=top_k),
            "restaurant_b": self.retrieve_for_restaurant(restaurant_id_b, query, top_k=top_k),
        }
