"""Food preference filtering for CompareBite."""

from __future__ import annotations

from typing import Any

import pandas as pd

VEG_SIGNALS = {"pure veg", "vegetarian", "vegan", "jain", "south indian", "udupi"}
NON_VEG_SIGNALS = {"chicken", "mutton", "fish", "seafood", "prawns", "biryani", "kebab", "bbq", "steak", "egg"}


def infer_dietary_support(row: pd.Series, food_items: set[str] | None = None) -> tuple[str, str]:
    """Infer dietary support from cuisines/dishes without making unsupported claims.

    Returns:
        (label, classification_source) where label is one of
        'vegetarian', 'non-vegetarian', 'both', or 'insufficient_evidence'.
    """
    text_parts = [
        str(row.get("cuisines") or ""),
        str(row.get("rest_type") or ""),
    ]
    if food_items:
        text_parts.extend(food_items)
    combined = " ".join(text_parts).lower()

    has_veg = any(sig in combined for sig in VEG_SIGNALS)
    has_non_veg = any(sig in combined for sig in NON_VEG_SIGNALS)

    if has_veg and has_non_veg:
        return "both", "inferred"
    if has_veg:
        return "vegetarian", "inferred"
    if has_non_veg:
        return "non-vegetarian", "inferred"
    return "insufficient_evidence", "insufficient_evidence"


def filter_by_preferences(
    restaurants_df: pd.DataFrame,
    food_items_df: pd.DataFrame | None = None,
    dietary_preference: str | None = None,
    cuisine: str | None = None,
    meal_type: str | None = None,
    food_item: str | None = None,
    max_budget: float | None = None,
) -> pd.DataFrame:
    """Filter restaurants by dietary preference, cuisine, meal type, food item, and budget."""
    df = restaurants_df.copy()

    if cuisine and cuisine.strip():
        cq = cuisine.strip().lower()
        df = df[df["cuisines"].fillna("").astype(str).str.lower().str.contains(cq, regex=False)]

    if meal_type and meal_type.strip():
        mq = meal_type.strip().lower()
        mask = (
            df["rest_type"].fillna("").astype(str).str.lower().str.contains(mq, regex=False)
            | df["cuisines"].fillna("").astype(str).str.lower().str.contains(mq, regex=False)
        )
        df = df[mask]

    if max_budget is not None and "approx_cost_for_two" in df.columns:
        df = df[df["approx_cost_for_two"].notna() & (df["approx_cost_for_two"] <= max_budget)]

    if food_item and food_item.strip() and food_items_df is not None and not food_items_df.empty:
        fq = food_item.strip().lower()
        matching_rids = set(
            food_items_df[
                food_items_df["food_item_normalized"].fillna("").str.contains(fq, regex=False)
            ]["restaurant_id"]
        )
        df = df[df["restaurant_id"].isin(matching_rids)]

    if df.empty:
        return df

    # Build dish lookup per restaurant for dietary inference
    dish_map: dict[str, set[str]] = {}
    if food_items_df is not None and not food_items_df.empty:
        for rid, grp in food_items_df.groupby("restaurant_id"):
            dish_map[str(rid)] = set(grp["food_item_normalized"].dropna().astype(str))

    labels: list[str] = []
    sources: list[str] = []
    for _, row in df.iterrows():
        lbl, src = infer_dietary_support(row, dish_map.get(str(row["restaurant_id"])))
        labels.append(lbl)
        sources.append(src)

    df["dietary_label"] = labels
    df["dietary_classification_source"] = sources

    if dietary_preference and dietary_preference.strip().lower() in {"vegetarian", "non-vegetarian", "both"}:
        pref = dietary_preference.strip().lower()
        if pref == "vegetarian":
            df = df[df["dietary_label"].isin(["vegetarian", "both"])]
        elif pref == "non-vegetarian":
            df = df[df["dietary_label"].isin(["non-vegetarian", "both"])]

    return df.reset_index(drop=True)
