"""Tests for restaurant recommendation ranking and service."""

import pandas as pd

from src.recommendations.recommendation_service import RecommendationService


def _build_test_data():
    restaurants = pd.DataFrame(
        [
            {
                "restaurant_id": "r1",
                "name": "Mane Thindi",
                "location": "Jayanagar",
                "listed_in_city": "Jayanagar",
                "address": "4th Block, Jayanagar",
                "cuisines": "South Indian",
                "rest_type": "Quick Bites",
                "rate": 4.5,
                "votes": 500,
                "approx_cost_for_two": 200.0,
            },
            {
                "restaurant_id": "r2",
                "name": "New Tiny Stall",
                "location": "Jayanagar",
                "listed_in_city": "Jayanagar",
                "address": "5th Block, Jayanagar",
                "cuisines": "South Indian",
                "rest_type": "Quick Bites",
                "rate": 4.9,
                "votes": 2,
                "approx_cost_for_two": 150.0,
            },
            {
                "restaurant_id": "r3",
                "name": "Empire Restaurant",
                "location": "Koramangala",
                "listed_in_city": "Koramangala",
                "address": "80 Feet Rd, Koramangala",
                "cuisines": "North Indian, Biryani",
                "rest_type": "Casual Dining",
                "rate": 4.1,
                "votes": 1200,
                "approx_cost_for_two": 700.0,
            },
        ]
    )
    reviews = pd.DataFrame(
        [{"restaurant_id": "r1", "review_text": f"rev {i}"} for i in range(15)]
        + [{"restaurant_id": "r2", "review_text": "rev 1"}]
    )
    return restaurants, reviews


def test_ranking_prefers_well_supported_over_low_review_count():
    restaurants, reviews = _build_test_data()
    service = RecommendationService(restaurants, reviews)
    res = service.recommend(location="Jayanagar", cuisine="South Indian")
    assert res["count"] == 2
    # Mane Thindi (4.5 with 15 reviews) should outrank New Tiny Stall (4.9 with 1 review)
    assert res["recommendations"][0]["name"] == "Mane Thindi"
    assert "Low review count" in res["recommendations"][1]["recommendation_reason"]


def test_missing_location_and_no_matches():
    restaurants, reviews = _build_test_data()
    service = RecommendationService(restaurants, reviews)

    # Missing location still works across all restaurants
    all_res = service.recommend(location=None, cuisine="Biryani")
    assert all_res["count"] == 1
    assert all_res["recommendations"][0]["name"] == "Empire Restaurant"

    # No matching restaurants
    none_res = service.recommend(location="Whitefield")
    assert none_res["count"] == 0
