"""Tests for restaurant recommendation ranking and service."""

import pandas as pd

from src.recommendations.ranker import rank_restaurants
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


def test_search_query_matches_restaurant_names_and_dataset_dishes():
    restaurants, reviews = _build_test_data()
    food_items = pd.DataFrame(
        [
            {
                "restaurant_id": "r1",
                "food_item_normalized": "masala dosa",
            }
        ]
    )
    service = RecommendationService(restaurants, reviews, food_items)

    dish_results = service.recommend(location="Jayanagar", query="masala dosa")
    name_results = service.recommend(location="Jayanagar", query="Mane Thindi")
    rating_results = service.recommend(location="Jayanagar", min_rating=4.8)

    assert [item["name"] for item in dish_results["recommendations"]] == ["Mane Thindi"]
    assert [item["name"] for item in name_results["recommendations"]] == ["Mane Thindi"]
    assert [item["name"] for item in rating_results["recommendations"]] == ["New Tiny Stall"]


def test_openstreetmap_listings_are_marked_without_fabricated_rating_confidence():
    listing = pd.DataFrame(
        [
            {
                "restaurant_id": "osm_1",
                "name": "Mysuru Cafe",
                "location": "Sarasvatipuram",
                "listed_in_city": "Mysuru",
                "city_aliases": "Mysore; Mysuru",
                "address": "Sarasvatipuram, Mysuru",
                "cuisines": None,
                "rest_type": "Fast Food",
                "rate": None,
                "votes": 0,
                "approx_cost_for_two": None,
                "data_source": "OpenStreetMap",
                "source_url": "https://www.openstreetmap.org/node/1",
            }
        ]
    )

    result = rank_restaurants(listing)[0]

    assert result["data_source"] == "OpenStreetMap"
    assert result["source_url"].endswith("/node/1")
    assert "no rating or review data supplied" in result["recommendation_reason"]
    assert "Low review count" not in result["recommendation_reason"]

    service = RecommendationService(listing, pd.DataFrame())
    mysuru_fast_food = service.recommend(location="Mysore", meal_type="Fast Food")
    assert [item["name"] for item in mysuru_fast_food["recommendations"]] == [
        "Mysuru Cafe"
    ]
