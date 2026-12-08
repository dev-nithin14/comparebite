"""Restaurant drawback and customer concern analyzer."""

from __future__ import annotations

from typing import Any

from src.comparison.review_evidence import (
    format_evidence_snippet,
    parse_numeric_rating,
    partition_reviews_by_sentiment,
)
from src.guardrails.evidence import format_drawback_claim

CONCERN_CATEGORIES: dict[str, list[str]] = {
    "food_quality": ["bland", "stale", "cold", "tasteless", "undercooked", "burnt", "bad food", "average food"],
    "hygiene": ["dirty", "hygiene", "cockroach", "hair", "unclean", "unhygienic", "smell", "insect"],
    "service_delays": ["slow", "late", "delay", "waited", "waiting", "took forever", "long time"],
    "customer_service": ["rude", "arrogant", "unfriendly", "ignored", "staff", "waiter", "manager"],
    "pricing": ["expensive", "overpriced", "costly", "not worth", "small portion", "overcharged"],
    "ambience": ["noisy", "crowded", "cramped", "hot", "loud", "uncomfortable", "seating"],
    "menu_limitations": ["limited menu", "out of stock", "not available", "few options", "no veg", "limited options"],
}


class DrawbackAnalyzer:
    """Identifies recurring customer-reported concerns while keeping analysis balanced."""

    def analyze(
        self,
        restaurant_name: str,
        reviews: list[dict[str, Any]],
    ) -> dict[str, Any]:
        """Analyze reviews for recurring drawbacks and balanced positive feedback."""
        if not reviews:
            return {
                "restaurant_name": restaurant_name,
                "status": "insufficient_evidence",
                "message": "Insufficient review evidence to analyze drawbacks.",
                "concerns": [],
                "positive_highlights": [],
            }

        positive_revs, negative_revs = partition_reviews_by_sentiment(reviews)
        # Scan negative, neutral (< 3.5), or unrated reviews for concern keywords
        non_positive_revs = [
            r for r in reviews
            if (parse_numeric_rating(r.get("review_rating")) is None or parse_numeric_rating(r.get("review_rating")) < 3.5)
        ]
        scan_pool = negative_revs if negative_revs else (non_positive_revs if non_positive_revs else reviews)

        concerns: list[dict[str, Any]] = []
        for category, keywords in CONCERN_CATEGORIES.items():
            matching = [
                rev
                for rev in scan_pool
                if any(kw in str(rev.get("review_text", "")).lower() for kw in keywords)
            ]
            if not matching:
                continue

            count = len(matching)
            frequency_type = "repeated_concern" if count >= 2 else "isolated_complaint"
            excerpt = str(matching[0].get("review_text", "")).strip()[:120]
            concerns.append(
                {
                    "issue": category.replace("_", " ").title(),
                    "summary": format_drawback_claim(
                        f"{category.replace('_', ' ')} issues mentioned in {count} review(s) (e.g., \"{excerpt}\")."
                    ),
                    "supporting_review_count": count,
                    "frequency_type": frequency_type,
                    "source_reviews": [format_evidence_snippet(r) for r in matching[:3]],
                }
            )

        if not concerns:
            return {
                "restaurant_name": restaurant_name,
                "status": "no_major_drawbacks_found",
                "message": "Insufficient negative review evidence for specific drawbacks.",
                "concerns": [],
                "positive_highlights": [format_evidence_snippet(r) for r in positive_revs[:3]],
            }

        concerns.sort(key=lambda c: c["supporting_review_count"], reverse=True)
        return {
            "restaurant_name": restaurant_name,
            "status": "analyzed",
            "concerns": concerns,
            "positive_highlights": [format_evidence_snippet(r) for r in positive_revs[:3]],
        }
