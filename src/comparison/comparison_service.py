"""Side-by-side restaurant comparison service for CompareBite."""

from __future__ import annotations

from typing import Any

import pandas as pd

from src.guardrails.evidence import (
    INSUFFICIENT_DIMENSION_MSG,
    INSUFFICIENT_WINNER_MSG,
    check_sufficient_reviews,
    has_dimension_evidence,
)
from src.llm.client import GroqLLMClient
from src.rag.retriever import ReviewRetriever

DIMENSION_KEYWORDS: dict[str, list[str]] = {
    "food": ["food", "taste", "dish", "dosa", "coffee", "biryani", "fresh", "delicious", "bland", "spicy"],
    "service": ["service", "staff", "waiter", "slow", "fast", "friendly", "rude", "hospitality"],
    "ambience": ["ambience", "atmosphere", "seating", "decor", "clean", "noisy", "crowd", "place"],
    "value": ["value", "price", "cost", "expensive", "cheap", "affordable", "portion", "worth"],
}


def _split_sentiment(reviews: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Split retrieved reviews into positive and negative buckets based on review_rating."""
    positive: list[dict[str, Any]] = []
    negative: list[dict[str, Any]] = []
    for rev in reviews:
        rating_str = str(rev.get("review_rating") or "")
        try:
            num = float(rating_str.replace("Rated", "").strip())
            if num >= 3.5:
                positive.append(rev)
            elif num <= 2.5:
                negative.append(rev)
        except ValueError:
            continue
    return positive, negative


class ComparisonService:
    """Compares two dataset restaurants across Food, Service, Ambience, and Value."""

    def __init__(
        self,
        restaurants_df: pd.DataFrame,
        retriever: ReviewRetriever,
        llm_client: GroqLLMClient | None = None,
    ) -> None:
        self.restaurants_df = restaurants_df
        self.retriever = retriever
        self.llm_client = llm_client

    def _find_restaurant(
        self,
        name: str | None = None,
        restaurant_id: str | None = None,
    ) -> dict[str, Any] | None:
        if restaurant_id and restaurant_id.strip():
            matches = self.restaurants_df[
                self.restaurants_df["restaurant_id"].astype(str) == restaurant_id.strip()
            ]
        elif name and name.strip():
            q = name.strip().lower()
            matches = self.restaurants_df[self.restaurants_df["name_normalized"] == q]
            if matches.empty:
                matches = self.restaurants_df[
                    self.restaurants_df["name_normalized"].str.contains(q, regex=False, na=False)
                ]
        else:
            return None

        if matches.empty:
            return None
        if "votes" in matches.columns:
            matches = matches.sort_values(by="votes", ascending=False)
        row = matches.iloc[0]
        return {
            "restaurant_id": str(row["restaurant_id"]),
            "name": row["name"],
            "location": None if pd.isna(row.get("location")) else row["location"],
            "cuisines": None if pd.isna(row.get("cuisines")) else row["cuisines"],
            "rest_type": None if pd.isna(row.get("rest_type")) else row["rest_type"],
            "rate": None if pd.isna(row.get("rate")) else float(row["rate"]),
            "votes": int(row.get("votes") or 0),
            "approx_cost_for_two": (
                None if pd.isna(row.get("approx_cost_for_two")) else float(row["approx_cost_for_two"])
            ),
        }

    def _summarize_dimension(
        self,
        dim: str,
        revs: list[dict[str, Any]],
        pos: list[dict[str, Any]],
        neg: list[dict[str, Any]],
    ) -> str:
        """Build an extractive, statistical summary grounded in retrieved reviews."""
        parts = [
            f"Across {len(revs)} retrieved review(s) for {dim}: {len(pos)} positive, {len(neg)} negative."
        ]
        if pos:
            excerpt = str(pos[0].get("review_text", "")).strip()[:140]
            parts.append(f'Praise example: "{excerpt}"')
        if neg:
            excerpt = str(neg[0].get("review_text", "")).strip()[:140]
            parts.append(f'Concern example: "{excerpt}"')
        return " ".join(parts)

    def _build_extractive_conclusion(
        self,
        meta_a: dict[str, Any],
        analysis_a: dict[str, Any],
        meta_b: dict[str, Any],
        analysis_b: dict[str, Any],
    ) -> str:
        """Build a grounded statistical/extractive conclusion when LLM is unavailable."""
        def _stats(meta: dict[str, Any], analysis: dict[str, Any]) -> str:
            dims = analysis["dimensions"]
            pos_total = sum(len(d.get("positive_feedback", [])) for d in dims.values())
            neg_total = sum(len(d.get("negative_feedback", [])) for d in dims.values())
            rate_str = f"{meta['rate']:.1f}/5" if meta.get("rate") is not None else "Rating N/A"
            cost_str = f"₹{int(meta['approx_cost_for_two'])} for two" if meta.get("approx_cost_for_two") is not None else "Price N/A"
            return (
                f"{meta['name']} ({rate_str}, {meta.get('votes', 0)} votes, {cost_str}) "
                f"has {len(analysis['all_reviews'])} retrieved review(s) with {pos_total} positive and {neg_total} negative dimension highlight(s)."
            )

        return (
            f"{_stats(meta_a, analysis_a)} {_stats(meta_b, analysis_b)} "
            "Neither restaurant is declared an automatic winner; compare the dimension-wise evidence above based on your preference."
        )

    def _analyze_restaurant_dimensions(self, restaurant_id: str) -> dict[str, Any]:
        dimensions: dict[str, Any] = {}
        all_reviews: list[dict[str, Any]] = []
        seen_ids: set[str] = set()

        for dim, keywords in DIMENSION_KEYWORDS.items():
            try:
                revs = self.retriever.retrieve_aspect_reviews(restaurant_id, dim, top_k=10)
            except Exception:
                revs = []

            # Also query for potential complaints on this dimension to avoid positive-only bias
            try:
                neg_probe = self.retriever.retrieve_for_restaurant(
                    restaurant_id, f"{dim} complaint slow bad overpriced poor", top_k=4
                )
            except Exception:
                neg_probe = []

            merged: list[dict[str, Any]] = []
            merged_ids: set[str] = set()
            for r in revs + neg_probe:
                rid_key = str(r.get("review_id") or r.get("chunk_id"))
                if rid_key not in merged_ids:
                    merged_ids.add(rid_key)
                    merged.append(r)
                if rid_key not in seen_ids:
                    seen_ids.add(rid_key)
                    all_reviews.append(r)

            if not has_dimension_evidence(merged, keywords):
                dimensions[dim] = {
                    "summary": INSUFFICIENT_DIMENSION_MSG,
                    "evidence": [],
                    "positive_feedback": [],
                    "negative_feedback": [],
                }
            else:
                pos, neg = _split_sentiment(merged)
                dimensions[dim] = {
                    "summary": self._summarize_dimension(dim, merged, pos, neg),
                    "evidence": merged[:4],
                    "positive_feedback": pos[:3],
                    "negative_feedback": neg[:3],
                }

        return {"dimensions": dimensions, "all_reviews": all_reviews}

    def compare(
        self,
        restaurant_a_name: str,
        restaurant_b_name: str,
        user_preference: str = "",
        restaurant_a_id: str | None = None,
        restaurant_b_id: str | None = None,
    ) -> dict[str, Any]:
        """Compare two restaurants side-by-side using retrieved review evidence."""
        meta_a = self._find_restaurant(name=restaurant_a_name, restaurant_id=restaurant_a_id)
        meta_b = self._find_restaurant(name=restaurant_b_name, restaurant_id=restaurant_b_id)

        # Comparing a restaurant with itself is never useful, even when the UI
        # is bypassed and the request is sent directly to the API.
        if (
            meta_a is not None
            and meta_b is not None
            and meta_a["restaurant_id"] == meta_b["restaurant_id"]
        ):
            return {
                "validation_error": "Choose two different restaurants to compare.",
                "restaurant_a": meta_a,
                "restaurant_b": meta_b,
            }

        missing = []
        if meta_a is None:
            missing.append(restaurant_a_name or str(restaurant_a_id))
        if meta_b is None:
            missing.append(restaurant_b_name or str(restaurant_b_id))
        if missing:
            return {
                "error": f"Restaurant(s) not found in dataset: {', '.join(missing)}",
                "restaurant_a": meta_a,
                "restaurant_b": meta_b,
            }

        analysis_a = self._analyze_restaurant_dimensions(meta_a["restaurant_id"])
        analysis_b = self._analyze_restaurant_dimensions(meta_b["restaurant_id"])

        ok_a, warn_a = check_sufficient_reviews(analysis_a["all_reviews"])
        ok_b, warn_b = check_sufficient_reviews(analysis_b["all_reviews"])

        warnings: list[str] = []
        if not ok_a:
            warnings.append(f"{meta_a['name']}: {warn_a}")
        if not ok_b:
            warnings.append(f"{meta_b['name']}: {warn_b}")

        if not ok_a or not ok_b:
            conclusion = INSUFFICIENT_WINNER_MSG
        else:
            # Keep the conclusion deterministic and tied to retrieved evidence.
            # An LLM can still paraphrase a supplied review into unsupported
            # claims, so it must not decide or invent the comparison outcome.
            conclusion = self._build_extractive_conclusion(
                meta_a, analysis_a, meta_b, analysis_b
            )

        def retrieval_mode(reviews: list[dict[str, Any]]) -> str:
            modes = {review.get("retrieval_mode", "unknown") for review in reviews}
            if not modes:
                return "none"
            return next(iter(modes)) if len(modes) == 1 else "mixed"

        return {
            "restaurant_a": {
                "metadata": meta_a,
                "dimensions": analysis_a["dimensions"],
                "review_count": len(analysis_a["all_reviews"]),
                "retrieval_mode": retrieval_mode(analysis_a["all_reviews"]),
            },
            "restaurant_b": {
                "metadata": meta_b,
                "dimensions": analysis_b["dimensions"],
                "review_count": len(analysis_b["all_reviews"]),
                "retrieval_mode": retrieval_mode(analysis_b["all_reviews"]),
            },
            "warnings": warnings,
            "conclusion": conclusion,
        }
