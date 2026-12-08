"""Tests for full index builder and multi-restaurant retrieval verification."""

from pathlib import Path

import pandas as pd

from src.rag.build_index import build_vector_index, verify_multi_restaurant_retrieval


def test_build_vector_index_idempotent_and_multi_restaurant(tmp_path: Path):
    restaurants_path = tmp_path / "restaurants.parquet"
    reviews_path = tmp_path / "structured_reviews.parquet"
    chroma_dir = tmp_path / "chroma_db"

    pd.DataFrame(
        [
            {"restaurant_id": "ra", "name": "Jalsa", "name_normalized": "jalsa", "votes": 775},
            {"restaurant_id": "rb", "name": "Spice Elephant", "name_normalized": "spice elephant", "votes": 787},
        ]
    ).to_parquet(restaurants_path, index=False)

    pd.DataFrame(
        [
            {
                "source_record_id": "r1",
                "restaurant_id": "ra",
                "restaurant_name": "Jalsa",
                "review_text": "Great North Indian buffet and warm ambience.",
                "review_rating": "Rated 4.0",
                "location": "Banashankari",
                "cuisines": "North Indian, Mughlai",
            },
            {
                "source_record_id": "r2",
                "restaurant_id": "rb",
                "restaurant_name": "Spice Elephant",
                "review_text": "Tasty Thai noodles and quick service.",
                "review_rating": "Rated 4.5",
                "location": "Banashankari",
                "cuisines": "Chinese, Thai",
            },
        ]
    ).to_parquet(reviews_path, index=False)

    stats1 = build_vector_index(
        parquet_path=reviews_path,
        persist_dir=chroma_dir,
        collection_name="test_col",
        batch_size=2,
        upsert_batch_size=2,
    )
    assert stats1["total_chunks_created"] == 2
    assert stats1["final_count"] == 2

    # Running again should not create duplicates
    stats2 = build_vector_index(
        parquet_path=reviews_path,
        persist_dir=chroma_dir,
        collection_name="test_col",
        batch_size=2,
        upsert_batch_size=2,
    )
    assert stats2["final_count"] == 2

    ver = verify_multi_restaurant_retrieval(
        restaurants_path=restaurants_path,
        persist_dir=chroma_dir,
        collection_name="test_col",
    )
    assert len(ver) == 2
    assert all(v["retrieved_count"] == 1 and v["strictly_isolated"] for v in ver)
