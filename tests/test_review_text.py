"""Tests for cleanup of review text shown to users."""

import pandas as pd

from src.data.extract_reviews import extract_structured_reviews
from src.data.review_text import clean_review_text
from src.rag.retriever import ReviewRetriever


class _NoisyVectorStore:
    def query_restaurant_reviews(self, restaurant_id, query, top_k):
        return [
            {
                "chunk_id": "noise",
                "review_text": "RATED\n faa faaa faaa",
                "metadata": {
                    "restaurant_id": restaurant_id,
                    "review_id": "noise",
                    "restaurant_name": "Test Cafe",
                    "review_rating": "Rated 5.0",
                    "location": "Jayanagar",
                    "cuisines": "Cafe",
                },
                "distance": 0.1,
            }
        ]


def test_retriever_skips_noise_and_returns_clean_fallback_text():
    reviews = pd.DataFrame(
        [
            {
                "source_record_id": "noise",
                "restaurant_id": "restaurant-a",
                "restaurant_name": "Test Cafe",
                "review_text": "RATED\n faa faaa faaa",
                "review_rating": "Rated 5.0",
                "location": "Jayanagar",
                "cuisines": "Cafe",
            },
            {
                "source_record_id": "useful",
                "restaurant_id": "restaurant-a",
                "restaurant_name": "Test Cafe",
                "review_text": "RATED\n Great food fa money.",
                "review_rating": "Rated 4.0",
                "location": "Jayanagar",
                "cuisines": "Cafe",
            },
        ]
    )
    retriever = ReviewRetriever(
        vector_store=_NoisyVectorStore(),
        reviews_df=reviews,
    )

    retrieved = retriever.retrieve_for_restaurant("restaurant-a", "food", top_k=3)

    assert [review["review_id"] for review in retrieved] == ["useful"]
    assert retrieved[0]["review_text"] == "Great food for money."


def test_extract_structured_reviews_filters_noise_and_cleans_prefix(tmp_path):
    reviews_path = tmp_path / "reviews.parquet"
    restaurants_path = tmp_path / "restaurants.parquet"
    output_path = tmp_path / "structured_reviews.parquet"
    pd.DataFrame(
        [
            {
                "review_id": "noise",
                "restaurant_id": "restaurant-a",
                "restaurant_name": "Test Cafe",
                "review_text": "RATED\n faa faaa faaa",
                "review_rating": "Rated 5.0",
                "location": "Jayanagar",
            },
            {
                "review_id": "useful",
                "restaurant_id": "restaurant-a",
                "restaurant_name": "Test Cafe",
                "review_text": "RATED\n Great food fa money.",
                "review_rating": "Rated 4.0",
                "location": "Jayanagar",
            },
        ]
    ).to_parquet(reviews_path, index=False)
    pd.DataFrame(
        [
            {
                "restaurant_id": "restaurant-a",
                "cuisines": "Cafe",
                "rest_type": "Cafe",
                "rate": 4.0,
                "votes": 10,
            }
        ]
    ).to_parquet(restaurants_path, index=False)

    extracted = extract_structured_reviews(
        reviews_path=reviews_path,
        restaurants_path=restaurants_path,
        output_path=output_path,
    )

    assert extracted["source_record_id"].tolist() == ["useful"]
    assert extracted["review_text"].tolist() == ["Great food for money."]
    assert clean_review_text("Chicken Fa Fa is good") == "Chicken Fa Fa is good"


def test_clean_review_text_preserves_fast_and_cleans_standalone_fa():
    assert clean_review_text("Service here is usually fast.") == "Service here is usually fast."
    assert clean_review_text("Great food fa money.") == "Great food for money."
    assert clean_review_text("faa faaa faaa") is None
