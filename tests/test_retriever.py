"""Tests for ReviewRetriever."""

from pathlib import Path

import pandas as pd

from src.rag.embeddings import EmbeddingModel
from src.rag.retriever import ReviewRetriever
from src.rag.vector_store import ReviewVectorStore


def test_keyword_fallback_uses_only_relevant_reviews():
    reviews = pd.DataFrame(
        [
            {
                "source_record_id": "review-1",
                "restaurant_id": "restaurant-a",
                "restaurant_name": "Mane Thindi",
                "review_text": "Crispy masala dosa with fresh chutney.",
                "review_rating": "Rated 5.0",
                "location": "Banashankari",
                "cuisines": "South Indian",
            },
            {
                "source_record_id": "review-2",
                "restaurant_id": "restaurant-a",
                "restaurant_name": "Mane Thindi",
                "review_text": "The staff were friendly.",
                "review_rating": "Rated 4.0",
                "location": "Banashankari",
                "cuisines": "South Indian",
            },
            {
                "source_record_id": "review-3",
                "restaurant_id": "restaurant-b",
                "restaurant_name": "Other Cafe",
                "review_text": "Great masala dosa.",
                "review_rating": "Rated 5.0",
                "location": "Indiranagar",
                "cuisines": "Cafe",
            },
        ]
    )
    retriever = ReviewRetriever(reviews_df=reviews)

    retrieved = retriever.retrieve_for_restaurant("restaurant-a", "masala dosa")
    assert len(retrieved) == 1
    assert retrieved[0]["review_id"] == "review-1"
    assert retrieved[0]["retrieval_mode"] == "keyword_fallback"
    assert retriever.retrieve_for_restaurant("restaurant-a", "quantum physics") == []


def test_retriever_isolation_and_relevant_irrelevant_queries(tmp_path: Path):
    model = EmbeddingModel()
    store = ReviewVectorStore(persist_dir=tmp_path / "chroma_ret", embedding_model=model)
    store.upsert_chunks(
        [
            {
                "chunk_id": "c1",
                "chunk_text": "Crispy masala dosa and hot filter coffee, very clean kitchen.",
                "restaurant_id": "rest_a",
                "restaurant_name": "Mane Thindi",
                "source_record_id": "r1",
                "review_rating": "Rated 5.0",
                "cuisines": "South Indian",
                "location": "Jayanagar",
            },
            {
                "chunk_id": "c2",
                "chunk_text": "Slow waiter service and noisy ambience.",
                "restaurant_id": "rest_b",
                "restaurant_name": "Bengaluru Coffee House",
                "source_record_id": "r2",
                "review_rating": "Rated 2.0",
                "cuisines": "Cafe",
                "location": "Jayanagar",
            },
        ]
    )

    retriever = ReviewRetriever(vector_store=store)

    # Relevant query for rest_a
    food_a = retriever.retrieve_aspect_reviews("rest_a", "food", top_k=3)
    assert len(food_a) == 1
    assert food_a[0]["restaurant_id"] == "rest_a"
    assert food_a[0]["review_id"] == "r1"
    assert "dosa" in food_a[0]["review_text"].lower()

    # Comparison isolation
    comp = retriever.retrieve_for_comparison("rest_a", "rest_b", top_k=3)
    assert all(r["restaurant_id"] == "rest_a" for r in comp["restaurant_a"])
    assert all(r["restaurant_id"] == "rest_b" for r in comp["restaurant_b"])

    # Irrelevant / non-existent restaurant returns empty
    missing = retriever.retrieve_for_restaurant("non_existent_id", "quantum physics", top_k=3)
    assert missing == []
