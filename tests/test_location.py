"""Tests for location-based restaurant discovery."""

import pandas as pd

from src.location.location_service import DISTANCE_UNAVAILABLE_NOTE, LocationService
from src.location.location_matcher import LocationMatcher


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


def test_mysore_alias_matches_city_listings_without_mysore_road_false_positives():
    restaurants = pd.DataFrame(
        [
            {
                "restaurant_id": "osm_mysuru",
                "name": "Mysuru Cafe",
                "location": "Sarasvatipuram",
                "listed_in_city": "Mysuru",
                "address": "Mysuru, Karnataka",
                "city_aliases": "Mysore; Mysuru",
            },
            {
                "restaurant_id": "blr_mysore_road",
                "name": "Bengaluru Restaurant",
                "location": "Mysore Road",
                "listed_in_city": "Banashankari",
                "address": "Mysore Road, Bengaluru",
                "city_aliases": None,
            },
        ]
    )
    matcher = LocationMatcher(restaurants)

    for query in ("Mysore", "Mysuru"):
        matches = matcher.match_by_locality(query)
        assert matches["restaurant_id"].tolist() == ["osm_mysuru"]
    assert matcher.match_by_locality("Mysore Road")["restaurant_id"].tolist() == [
        "blr_mysore_road"
    ]
    assert {"Mysore", "Mysuru"}.issubset(matcher.list_available_locations())


def test_available_locations_include_city_listing_values():
    restaurants = pd.DataFrame(
        [
            {
                "restaurant_id": "r1",
                "name": "Mane Thindi",
                "location": "Jayanagar",
                "listed_in_city": "Bengaluru Central",
            },
        ]
    )
    matcher = LocationMatcher(restaurants)

    assert {"Jayanagar", "Bengaluru Central"}.issubset(
        matcher.list_available_locations()
    )


def test_exact_locality_does_not_include_other_areas_from_address_text():
    restaurants = pd.DataFrame(
        [
            {
                "restaurant_id": "indiranagar",
                "location": "Indiranagar",
                "listed_in_city": "Indiranagar",
                "address": "100 Feet Road, Indiranagar",
            },
            {
                "restaurant_id": "outer_road",
                "location": "Outer Ring Road",
                "listed_in_city": "Indiranagar",
                "address": "Near Indiranagar Metro Station",
            },
        ]
    )
    matcher = LocationMatcher(restaurants)

    matches = matcher.match_by_locality("Indiranagar")

    assert matches["restaurant_id"].tolist() == ["indiranagar"]
