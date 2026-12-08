"""Tests for food preference filtering."""

import pandas as pd

from src.recommendations.preference_filter import filter_by_preferences


def test_preference_filtering_and_inferred_dietary_labels():
    restaurants = pd.DataFrame(
        [
            {
                "restaurant_id": "r1",
                "name": "Udupi Sagar",
                "cuisines": "South Indian, Pure Veg",
                "rest_type": "Quick Bites",
                "approx_cost_for_two": 250.0,
            },
            {
                "restaurant_id": "r2",
                "name": "Biryani House",
                "cuisines": "Biryani, North Indian",
                "rest_type": "Casual Dining",
                "approx_cost_for_two": 600.0,
            },
            {
                "restaurant_id": "r3",
                "name": "Mystery Cafe",
                "cuisines": "Continental",
                "rest_type": "Cafe",
                "approx_cost_for_two": 500.0,
            },
        ]
    )
    food_items = pd.DataFrame(
        [
            {"restaurant_id": "r1", "food_item_normalized": "masala dosa"},
            {"restaurant_id": "r2", "food_item_normalized": "chicken biryani"},
        ]
    )

    veg = filter_by_preferences(restaurants, food_items, dietary_preference="vegetarian")
    assert len(veg) == 1
    assert veg.iloc[0]["name"] == "Udupi Sagar"
    assert veg.iloc[0]["dietary_classification_source"] == "inferred"

    non_veg = filter_by_preferences(restaurants, food_items, dietary_preference="non-vegetarian")
    assert len(non_veg) == 1
    assert non_veg.iloc[0]["name"] == "Biryani House"

    # Mystery Cafe has no veg/non-veg evidence -> labeled insufficient_evidence
    all_df = filter_by_preferences(restaurants, food_items)
    mystery = all_df[all_df["name"] == "Mystery Cafe"].iloc[0]
    assert mystery["dietary_label"] == "insufficient_evidence"

    # Budget + food item filter
    by_dish = filter_by_preferences(restaurants, food_items, food_item="dosa", max_budget=300.0)
    assert len(by_dish) == 1
    assert by_dish.iloc[0]["name"] == "Udupi Sagar"
