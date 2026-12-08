"""Food item extraction preserving restaurant associations."""

from __future__ import annotations

import ast
from typing import Any

import pandas as pd

from src.data.clean_dataset import normalize_text


def parse_menu_items(raw_menu: Any) -> list[str]:
    """Parse stringified menu_item list without fabricating missing entries."""
    if raw_menu is None or (isinstance(raw_menu, float) and pd.isna(raw_menu)):
        return []
    text = str(raw_menu).strip()
    if not text or text == "[]":
        return []
    try:
        parsed = ast.literal_eval(text)
    except (ValueError, SyntaxError):
        return []
    if not isinstance(parsed, list):
        return []
    items: list[str] = []
    for entry in parsed:
        cleaned = normalize_text(entry)
        if cleaned:
            items.append(cleaned)
    return items


def extract_food_items(
    restaurants_df: pd.DataFrame,
    existing_food_items_df: pd.DataFrame | None = None,
) -> pd.DataFrame:
    """Extract food items from dish_liked (or existing food_items) and menu_item."""
    rows: list[dict[str, Any]] = []
    seen: set[tuple[str, str]] = set()

    if existing_food_items_df is not None and not existing_food_items_df.empty:
        for row in existing_food_items_df.itertuples(index=False):
            key = (str(row.restaurant_id), str(row.food_item_normalized))
            if key in seen:
                continue
            seen.add(key)
            rows.append(
                {
                    "restaurant_id": str(row.restaurant_id),
                    "restaurant_name": row.restaurant_name,
                    "location": row.location,
                    "food_item": row.food_item,
                    "food_item_normalized": row.food_item_normalized,
                    "source": getattr(row, "source", "dish_liked"),
                }
            )

    if "menu_item" in restaurants_df.columns:
        for row in restaurants_df.itertuples(index=False):
            rid = str(row.restaurant_id)
            for item in parse_menu_items(row.menu_item):
                key = (rid, item.lower())
                if key in seen:
                    continue
                seen.add(key)
                rows.append(
                    {
                        "restaurant_id": rid,
                        "restaurant_name": row.name,
                        "location": getattr(row, "location", None),
                        "food_item": item,
                        "food_item_normalized": item.lower(),
                        "source": "menu_item",
                    }
                )

    return pd.DataFrame(rows)
