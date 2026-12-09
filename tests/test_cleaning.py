"""Tests for data cleaning pipeline."""

import pandas as pd

from src.data.clean_dataset import (
    clean_dataset,
    normalize_cuisines,
    parse_cost,
    parse_rating,
    parse_reviews_list,
)


def test_parse_rating():
    assert parse_rating("4.1/5") == 4.1
    assert parse_rating(" 3.8 / 5 ") == 3.8
    assert parse_rating("NEW") is None
    assert parse_rating("-") is None
    assert parse_rating(None) is None


def test_parse_cost():
    assert parse_cost("1,200") == 1200.0
    assert parse_cost("800") == 800.0
    assert parse_cost(None) is None
    assert parse_cost("invalid") is None


def test_normalize_cuisines():
    assert normalize_cuisines("North Indian,  Chinese, north indian ") == "North Indian, Chinese"
    assert normalize_cuisines(None) is None


def test_parse_reviews_list_cleans_rating_prefix_and_noise():
    raw = "[('Rated 4.0', ' RATED\\n  Great food &   service!  '), ('Rated 1.0', 'faa faaa faaa'), ('Rated 5.0', 'Loved it')]"
    parsed = parse_reviews_list(raw)
    assert len(parsed) == 2
    assert parsed[0] == ("Rated 4.0", "Great food & service!")
    assert parsed[1] == ("Rated 5.0", "Loved it")
    assert parse_reviews_list("[]") == []


def test_clean_dataset_deduplicates_restaurants_and_reviews():
    raw_df = pd.DataFrame(
        [
            {
                "url": "u1",
                "address": "Addr 1",
                "name": "  Cafe   One ",
                "online_order": "Yes",
                "book_table": "No",
                "rate": "4.2/5",
                "votes": 100,
                "phone": "123",
                "location": "Indiranagar",
                "rest_type": "Cafe",
                "dish_liked": "Pasta, Coffee",
                "cuisines": "Cafe, Italian, cafe",
                "approx_cost(for two people)": "1,000",
                "reviews_list": "[('Rated 4.0', 'Nice coffee'), ('Rated 4.0', 'Nice coffee')]",
                "menu_item": "[]",
                "listed_in(type)": "Cafes",
                "listed_in(city)": "Indiranagar",
            },
            {
                "url": "u2",
                "address": "Addr 1",
                "name": "Cafe One",
                "online_order": "Yes",
                "book_table": "No",
                "rate": "NEW",
                "votes": 50,
                "phone": None,
                "location": "Indiranagar",
                "rest_type": "Cafe",
                "dish_liked": None,
                "cuisines": "Cafe, Italian",
                "approx_cost(for two people)": None,
                "reviews_list": "[('Rated 4.0', 'Nice coffee'), ('Rated 5.0', 'Great pasta')]",
                "menu_item": "[]",
                "listed_in(type)": "Delivery",
                "listed_in(city)": "Indiranagar",
            },
        ]
    )

    restaurants_df, reviews_df, food_items_df = clean_dataset(raw_df)

    assert len(restaurants_df) == 1
    assert restaurants_df.iloc[0]["name"] == "Cafe One"
    assert restaurants_df.iloc[0]["rate"] == 4.2
    assert restaurants_df.iloc[0]["approx_cost_for_two"] == 1000.0
    assert restaurants_df.iloc[0]["cuisines"] == "Cafe, Italian"

    assert len(reviews_df) == 2
    assert set(reviews_df["review_text"]) == {"Nice coffee", "Great pasta"}

    assert len(food_items_df) == 2
    assert set(food_items_df["food_item"]) == {"Pasta", "Coffee"}
