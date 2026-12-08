"""Review extraction and structuring for CompareBite."""

from __future__ import annotations

import logging
from pathlib import Path

import pandas as pd

logger = logging.getLogger(__name__)

PROCESSED_DIR = Path("data/processed")


def extract_structured_reviews(
    reviews_path: Path = PROCESSED_DIR / "reviews.parquet",
    restaurants_path: Path = PROCESSED_DIR / "restaurants.parquet",
    output_path: Path = PROCESSED_DIR / "structured_reviews.parquet",
) -> pd.DataFrame:
    """Enrich extracted reviews with restaurant metadata while preserving original text."""
    reviews_df = pd.read_parquet(reviews_path)
    restaurants_df = pd.read_parquet(restaurants_path)

    # Filter out any empty/whitespace-only review texts
    valid_mask = reviews_df["review_text"].notna() & (
        reviews_df["review_text"].astype(str).str.strip() != ""
    )
    valid_reviews = reviews_df[valid_mask].copy()

    # Rename review_id to source_record_id for clarity
    valid_reviews = valid_reviews.rename(columns={"review_id": "source_record_id"})

    # Join useful restaurant metadata
    meta_cols = ["restaurant_id", "cuisines", "rest_type", "rate", "votes"]
    meta_df = restaurants_df[meta_cols].rename(
        columns={"rate": "restaurant_rate", "votes": "restaurant_votes"}
    )
    structured_df = valid_reviews.merge(meta_df, on="restaurant_id", how="left")

    # Reorder columns cleanly
    ordered_cols = [
        "source_record_id",
        "restaurant_id",
        "restaurant_name",
        "review_text",
        "review_rating",
        "location",
        "cuisines",
        "rest_type",
        "restaurant_rate",
        "restaurant_votes",
    ]
    structured_df = structured_df[ordered_cols]

    output_path.parent.mkdir(parents=True, exist_ok=True)
    structured_df.to_parquet(output_path, index=False)
    logger.info("Extracted %d valid structured reviews to %s", len(structured_df), output_path)
    return structured_df


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    df = extract_structured_reviews()
    print(f"Valid reviews extracted: {len(df)}")


if __name__ == "__main__":
    main()
