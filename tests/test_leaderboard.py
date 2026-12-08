"""Tests for food item ranking and leaderboard service."""

import pandas as pd

from src.leaderboard.leaderboard_service import LeaderboardService


def test_leaderboard_mentions_spellings_mixed_feedback_and_filters():
    food_items = pd.DataFrame(
        [
            {"restaurant_id": "r1", "restaurant_name": "Mane Thindi", "location": "Jayanagar", "food_item": "Masala Dosa"},
            {"restaurant_id": "r1", "restaurant_name": "Mane Thindi", "location": "Jayanagar", "food_item": "masala  dosa!"},
            {"restaurant_id": "r2", "restaurant_name": "Cafe Two", "location": "Indiranagar", "food_item": "Cold Coffee"},
            {"restaurant_id": "r2", "restaurant_name": "Cafe Two", "location": "Indiranagar", "food_item": ""},
        ]
    )
    reviews = pd.DataFrame(
        [
            {"restaurant_id": "r1", "review_rating": "Rated 5.0", "review_text": "Best masala dosa in town!"},
            {"restaurant_id": "r1", "review_rating": "Rated 2.0", "review_text": "Masala dosa was cold today."},
            {"restaurant_id": "r2", "review_rating": "Rated 4.0", "review_text": "Nice cold coffee."},
        ]
    )

    service = LeaderboardService(food_items, reviews)
    res = service.get_leaderboard(top_n=5)

    assert res["title"] == "Most Mentioned Food Items"
    assert res["count"] == 2
    top = res["items"][0]
    assert top["rank"] == 1
    assert top["food_item"] == "Masala Dosa"
    assert top["mention_count"] == 2
    assert top["positive_feedback"] == 1
    assert top["negative_feedback"] == 1
    assert "Mixed feedback" in top["summary"]

    # Restaurant-specific ranking
    rest_only = service.get_leaderboard(restaurant_id="r2")
    assert rest_only["count"] == 1
    assert rest_only["items"][0]["food_item"] == "Cold Coffee"

    # No available food items
    empty_service = LeaderboardService(pd.DataFrame())
    empty_res = empty_service.get_leaderboard()
    assert empty_res["count"] == 0
    assert empty_res["items"] == []
