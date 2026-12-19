"""End-to-end integration tests against real processed data and frontend static files."""

import re
from pathlib import Path

import pandas as pd
from fastapi.testclient import TestClient

from src.api.main import app
from src.api.routes import set_context
from src.data.review_text import clean_review_text


def test_real_dataset_and_frontend_serving(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    set_context(None)
    client = TestClient(app)

    # 1. Health check on real processed data
    health = client.get("/api/health")
    assert health.status_code == 200
    h = health.json()
    zomato_restaurants = pd.read_parquet(
        Path(__file__).resolve().parents[1]
        / "data"
        / "processed"
        / "restaurants.parquet"
    )
    assert h["restaurants_count"] == len(zomato_restaurants)
    assert h["reviews_count"] == 30670
    assert h["food_items_count"] == 23525

    runtime_catalog = client.get("/api/restaurants?limit=20000")
    assert runtime_catalog.status_code == 200
    runtime_catalog_data = runtime_catalog.json()
    assert runtime_catalog_data["total_matches"] == len(zomato_restaurants)
    assert {
        restaurant["restaurant_id"]
        for restaurant in runtime_catalog_data["restaurants"]
    } == set(zomato_restaurants["restaurant_id"].astype(str))

    # 2. Discover real restaurants in Indiranagar
    disc = client.get("/api/discover?location=Indiranagar&limit=5")
    assert disc.status_code == 200
    d = disc.json()
    assert d["distance_available"] is False
    assert d["count"] == 5
    assert all(
        restaurant["location"] == "Indiranagar"
        for restaurant in d["recommendations"]
    )
    indiranagar_list = client.get(
        "/api/restaurants?location=Indiranagar&limit=20000"
    ).json()
    assert all(
        restaurant["location"] == "Indiranagar"
        for restaurant in indiranagar_list["restaurants"]
    )
    first = d["recommendations"][0]
    second = d["recommendations"][1]

    # 3. Compare two real restaurants
    comp = client.post(
        "/api/compare",
        json={
            "restaurant_a": first["name"],
            "restaurant_b": second["name"],
            "restaurant_a_id": first["restaurant_id"],
            "restaurant_b_id": second["restaurant_id"],
            "preference": "dinner",
        },
    )
    assert comp.status_code == 200
    c = comp.json()
    assert "dimensions" in c["restaurant_a"]
    assert "conclusion" in c

    # 3a. Verify the requested real breakfast comparison uses dataset evidence.
    mane_results = client.get("/api/restaurants?q=Mane Thindi&limit=10").json()["restaurants"]
    coffee_results = client.get(
        "/api/restaurants?q=Bengaluru Coffee House&limit=10"
    ).json()["restaurants"]
    mane = next(r for r in mane_results if r["name"] == "Mane Thindi")
    coffee = next(r for r in coffee_results if r["name"] == "Bengaluru Coffee House")
    breakfast = client.post(
        "/api/compare",
        json={
            "restaurant_a": mane["name"],
            "restaurant_a_id": mane["restaurant_id"],
            "restaurant_b": coffee["name"],
            "restaurant_b_id": coffee["restaurant_id"],
            "preference": "breakfast",
        },
    )
    assert breakfast.status_code == 200
    comparison = breakfast.json()
    assert set(comparison["restaurant_a"]["dimensions"]) == {"food", "service", "ambience", "value"}
    assert comparison["restaurant_a"]["review_count"] > 0
    assert comparison["restaurant_b"]["review_count"] > 0

    demo_reviews = pd.read_parquet(
        Path(__file__).resolve().parents[1] / "data" / "processed" / "demo_reviews.parquet"
    )
    for key, restaurant in (
        ("restaurant_a", mane),
        ("restaurant_b", coffee),
    ):
        source_texts = {
            clean_review_text(text)
            for text in demo_reviews.loc[
                demo_reviews["restaurant_id"] == restaurant["restaurant_id"], "review_text"
            ].dropna()
        }
        evidence = [
            review
            for dimension in comparison[key]["dimensions"].values()
            for review in dimension["evidence"]
        ]
        assert evidence
        assert all(review["restaurant_id"] == restaurant["restaurant_id"] for review in evidence)
        assert all(review["review_text"] in source_texts for review in evidence)

    # 4. Drawbacks & Restaurant details for real restaurant
    db = client.get(f"/api/drawbacks?restaurant_id={first['restaurant_id']}")
    assert db.status_code == 200
    assert db.json()["metadata"]["name"] == first["name"]

    det = client.get(f"/api/restaurants/{first['restaurant_id']}")
    assert det.status_code == 200
    details = det.json()
    assert details["metadata"]["restaurant_id"] == first["restaurant_id"]
    assert all(not review["review_text"].startswith("RATED") for review in details["reviews"])
    assert all(
        not re.search(r"\bf+a{2,}\b", review["review_text"], re.IGNORECASE)
        for review in details["reviews"]
    )

    # 5. Food Leaderboard on real food_items
    lb = client.get("/api/leaderboard?location=Indiranagar&limit=5")
    assert lb.status_code == 200
    assert lb.json()["title"] == "Most Mentioned Food Items"
    assert lb.json()["count"] > 0

    # 6. All 7 frontend pages + index.html + shared/api.js served cleanly
    pages = [
        "/",
        "/index.html",
        "/home/HomePage.html",
        "/discover-nearby/DiscoverNearby.html",
        "/compare-restaurants/CompareRestaurants.html",
        "/drawbacks-reviews/DrawbacksAndReviews.html",
        "/food-leaderboard/FoodLeaderboard.html",
        "/restaurant-details/RestaurantDetails.html",
        "/about/AboutCompareBite.html",
        "/shared/api.js",
    ]
    for page in pages:
        resp = client.get(page)
        assert resp.status_code == 200, f"Failed to serve {page}"

    home = client.get("/home/HomePage.html").text
    assert "googleusercontent.com" not in home
    assert 'role="img"' in home
