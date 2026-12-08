"""Tests for location-based restaurant discovery."""

import pandas as pd

from src.location.location_service import DISTANCE_UNAVAILABLE_NOTE, LocationService


def _sample_df() -> pd.DataFrame:
    return pd.DataFrame(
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
                "name": "Toit",
                "location": "Indiranagar",
                "listed_in_city": "Indiranagar",
                "address": "100 Feet Road, Indiranagar",
                "cuisines": "Italian, Continental",
                "rest_type": "Microbrewery",
                "rate": 4.7,
                "votes": 2000,
                "approx_cost_for_two": 1500.0,
            },
        ]
    )


def test_discover_by_location_and_filters():
    service = LocationService(_sample_df())
    res = service.discover_by_location(manual_location="Jayanagar", max_cost=300.0)
    assert res["distance_available"] is False
    assert res["note"] == DISTANCE_UNAVAILABLE_NOTE
    assert len(res["restaurants"]) == 1
    assert res["restaurants"][0]["name"] == "Mane Thindi"


def test_discover_missing_and_no_match():
    service = LocationService(_sample_df())
    empty_res = service.discover_by_location(manual_location=None)
    assert empty_res["restaurants"] == []

    no_match = service.discover_by_location(manual_location="Whitefield")
    assert no_match["restaurants"] == []
    assert "No restaurants found" in no_match["note"]
