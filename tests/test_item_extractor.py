"""Tests for food item extraction."""

import pandas as pd

from src.leaderboard.item_extractor import extract_food_items, parse_menu_items


def test_parse_menu_items_and_extract_food_items():
    assert parse_menu_items("[]") == []
    assert parse_menu_items("['Masala Dosa', 'Idli']") == ["Masala Dosa", "Idli"]

    restaurants = pd.DataFrame(
        [
            {
                "restaurant_id": "r1",
                "name": "Mane Thindi",
                "location": "Jayanagar",
                "menu_item": "['Filter Coffee']",
            }
        ]
    )
    existing = pd.DataFrame(
        [
            {
                "restaurant_id": "r1",
                "restaurant_name": "Mane Thindi",
                "location": "Jayanagar",
                "food_item": "Masala Dosa",
                "food_item_normalized": "masala dosa",
                "source": "dish_liked",
            }
        ]
    )

    df = extract_food_items(restaurants, existing)
    assert len(df) == 2
    assert set(df["food_item"]) == {"Masala Dosa", "Filter Coffee"}
    assert set(df["restaurant_id"]) == {"r1"}
