"""Data cleaning pipeline for CompareBite."""

from __future__ import annotations

import ast
import hashlib
import logging
import re
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from src.data.load_dataset import load_zomato_dataset
from src.data.review_text import clean_review_text

logger = logging.getLogger(__name__)

PROCESSED_DIR = Path("data/processed")


def normalize_text(value: Any) -> str | None:
    """Strip and collapse internal whitespace; return None for missing/empty values."""
    if value is None or (isinstance(value, float) and np.isnan(value)):
        return None
    text = re.sub(r"\s+", " ", str(value)).strip()
    if not text or text.lower() in {"nan", "none", "null", "-"}:
        return None
    return text


def parse_rating(value: Any) -> float | None:
    """Parse Zomato rating strings like '4.1/5' into float; return None for 'NEW'/'-'/missing."""
    text = normalize_text(value)
    if text is None or text.upper() == "NEW":
        return None
    match = re.match(r"^(\d+(?:\.\d+)?)\s*/\s*5$", text)
    if match:
        return float(match.group(1))
    try:
        val = float(text)
        return val if 0.0 <= val <= 5.0 else None
    except ValueError:
        return None


def parse_cost(value: Any) -> float | None:
    """Parse cost strings like '1,200' into numeric float; return None if missing/invalid."""
    text = normalize_text(value)
    if text is None:
        return None
    cleaned = text.replace(",", "")
    try:
        val = float(cleaned)
        return val if val >= 0 else None
    except ValueError:
        return None


def normalize_cuisines(value: Any) -> str | None:
    """Normalize comma-separated cuisine names without fabricating missing values."""
    text = normalize_text(value)
    if text is None:
        return None
    parts = [re.sub(r"\s+", " ", p).strip() for p in text.split(",")]
    seen: dict[str, str] = {}
    for p in parts:
        if p and p.lower() not in seen:
            seen[p.lower()] = p
    return ", ".join(seen.values()) if seen else None


def make_restaurant_id(name_norm: str, location_norm: str | None) -> str:
    """Generate a deterministic short ID for a restaurant."""
    key = f"{name_norm}::{location_norm or 'unknown'}"
    return hashlib.sha1(key.encode("utf-8")).hexdigest()[:12]


def parse_reviews_list(raw_reviews: Any) -> list[tuple[str | None, str]]:
    """Parse stringified reviews_list into (rating_str, cleaned_review_text) pairs."""
    if raw_reviews is None or (isinstance(raw_reviews, float) and np.isnan(raw_reviews)):
        return []
    text = str(raw_reviews).strip()
    if not text or text == "[]":
        return []
    try:
        parsed = ast.literal_eval(text)
    except (ValueError, SyntaxError):
        return []
    if not isinstance(parsed, list):
        return []

    results: list[tuple[str | None, str]] = []
    for item in parsed:
        if not isinstance(item, (tuple, list)) or len(item) < 2:
            continue
        rating_raw, review_raw = item[0], item[1]
        if review_raw is None:
            continue
        review_str = clean_review_text(review_raw)
        if not review_str:
            continue
        rating_str = str(rating_raw).strip() if rating_raw is not None else None
        results.append((rating_str, review_str))
    return results


def clean_dataset(
    df: pd.DataFrame,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Clean raw Zomato DataFrame into restaurants, reviews, and food_items DataFrames."""
    work = df.copy()

    work["name_clean"] = work["name"].apply(normalize_text)
    work = work[work["name_clean"].notna()].copy()
    work["name_normalized"] = work["name_clean"].str.lower()

    work["location_clean"] = work["location"].apply(normalize_text)
    work["location_normalized"] = work["location_clean"].str.lower()
    work["listed_in_city_clean"] = work["listed_in(city)"].apply(normalize_text)
    work["address_clean"] = work["address"].apply(normalize_text)
    work["rest_type_clean"] = work["rest_type"].apply(normalize_text)
    work["cuisines_clean"] = work["cuisines"].apply(normalize_cuisines)
    work["rate_clean"] = work["rate"].apply(parse_rating)
    work["votes_clean"] = pd.to_numeric(work["votes"], errors="coerce").fillna(0).astype(int)
    work["approx_cost_for_two"] = work["approx_cost(for two people)"].apply(parse_cost)

    work["restaurant_id"] = [
        make_restaurant_id(n, l)
        for n, l in zip(work["name_normalized"], work["location_normalized"])
    ]

    # Sort so highest votes / non-null rate is kept when deduplicating restaurants
    work = work.sort_values(
        by=["votes_clean", "rate_clean"],
        ascending=[False, False],
        na_position="last",
    )

    restaurants_df = (
        work.drop_duplicates(subset=["restaurant_id"], keep="first")[
            [
                "restaurant_id",
                "name_clean",
                "name_normalized",
                "location_clean",
                "listed_in_city_clean",
                "address_clean",
                "rest_type_clean",
                "cuisines_clean",
                "rate_clean",
                "votes_clean",
                "approx_cost_for_two",
                "online_order",
                "book_table",
                "url",
                "phone",
            ]
        ]
        .rename(
            columns={
                "name_clean": "name",
                "location_clean": "location",
                "listed_in_city_clean": "listed_in_city",
                "address_clean": "address",
                "rest_type_clean": "rest_type",
                "cuisines_clean": "cuisines",
                "rate_clean": "rate",
                "votes_clean": "votes",
            }
        )
        .reset_index(drop=True)
    )

    # Extract and deduplicate reviews per restaurant while preserving original review text
    review_rows: list[dict[str, Any]] = []
    seen_reviews: set[tuple[str, str]] = set()
    for row in work.itertuples(index=False):
        rid = row.restaurant_id
        rname = row.name_clean
        rloc = row.location_clean
        for rating_str, review_text in parse_reviews_list(row.reviews_list):
            dedup_key = (rid, review_text)
            if dedup_key in seen_reviews:
                continue
            seen_reviews.add(dedup_key)
            review_rows.append(
                {
                    "review_id": hashlib.sha1(f"{rid}::{review_text}".encode("utf-8")).hexdigest()[:16],
                    "restaurant_id": rid,
                    "restaurant_name": rname,
                    "location": rloc,
                    "review_rating": rating_str,
                    "review_text": review_text,
                }
            )
    reviews_df = pd.DataFrame(review_rows)

    # Extract food items from dish_liked
    food_rows: list[dict[str, Any]] = []
    seen_food: set[tuple[str, str]] = set()
    for row in work.drop_duplicates(subset=["restaurant_id"], keep="first").itertuples(index=False):
        dishes_raw = normalize_text(row.dish_liked)
        if not dishes_raw:
            continue
        for dish in dishes_raw.split(","):
            dish_clean = normalize_text(dish)
            if not dish_clean:
                continue
            key = (row.restaurant_id, dish_clean.lower())
            if key in seen_food:
                continue
            seen_food.add(key)
            food_rows.append(
                {
                    "restaurant_id": row.restaurant_id,
                    "restaurant_name": row.name_clean,
                    "location": row.location_clean,
                    "food_item": dish_clean,
                    "food_item_normalized": dish_clean.lower(),
                    "source": "dish_liked",
                }
            )
    food_items_df = pd.DataFrame(food_rows)

    return restaurants_df, reviews_df, food_items_df


def save_cleaned_data(
    restaurants_df: pd.DataFrame,
    reviews_df: pd.DataFrame,
    food_items_df: pd.DataFrame,
    output_dir: Path = PROCESSED_DIR,
) -> None:
    """Save cleaned DataFrames to Parquet files."""
    output_dir.mkdir(parents=True, exist_ok=True)
    restaurants_df.to_parquet(output_dir / "restaurants.parquet", index=False)
    reviews_df.to_parquet(output_dir / "reviews.parquet", index=False)
    food_items_df.to_parquet(output_dir / "food_items.parquet", index=False)
    logger.info(
        "Saved cleaned data to %s: %d restaurants, %d reviews, %d food items.",
        output_dir,
        len(restaurants_df),
        len(reviews_df),
        len(food_items_df),
    )


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    raw_df = load_zomato_dataset()
    restaurants_df, reviews_df, food_items_df = clean_dataset(raw_df)
    save_cleaned_data(restaurants_df, reviews_df, food_items_df)


if __name__ == "__main__":
    main()
