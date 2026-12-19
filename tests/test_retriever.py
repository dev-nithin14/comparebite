"""Tests for ReviewRetriever."""

from pathlib import Path

import pandas as pd

from src.rag.embeddings import EmbeddingModel
from src.rag.retriever import ASPECT_QUERIES, ASPECT_QUERY_VARIANTS, ReviewRetriever
from src.rag.vector_store import ReviewVectorStore


class _RecordingVectorStore:
    def __init__(self):
        self.queries = []

    def query_restaurant_reviews(self, restaurant_id, query, top_k=5):
        self.queries.append((restaurant_id, query, top_k))
        return []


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


def test_aspect_queries_are_specific_and_forwarded_to_vector_store():
    store = _RecordingVectorStore()
    retriever = ReviewRetriever(vector_store=store)

    for aspect in ("food", "service", "ambience", "value"):
        assert retriever.retrieve_aspect_reviews("restaurant-a", aspect, top_k=7) == []

    expected = []
    for aspect in ("food", "service", "ambience", "value"):
        expected.extend(
            ("restaurant-a", query, 7)
            for query in (ASPECT_QUERIES[aspect], *ASPECT_QUERY_VARIANTS.get(aspect, ()))
        )
    assert store.queries == expected
    assert "waiter service" in ASPECT_QUERIES["service"]
    assert "portion size" in ASPECT_QUERIES["value"]
    assert "ambience is not that good" in ASPECT_QUERY_VARIANTS["ambience"]


def test_aspect_query_variants_are_interleaved_to_recover_sparse_evidence():
    class VariantVectorStore:
        def query_restaurant_reviews(self, restaurant_id, query, top_k=5):
            if query == ASPECT_QUERIES["ambience"]:
                ids = ["base-1", "base-2"]
            else:
                ids = ["variant-1"]
            return [
                {
                    "chunk_id": review_id,
                    "review_text": f"Review {review_id} mentions ambience.",
                    "metadata": {
                        "restaurant_id": restaurant_id,
                        "review_id": review_id,
                    },
                    "distance": 0.1,
                }
                for review_id in ids[:top_k]
            ]

    retriever = ReviewRetriever(vector_store=VariantVectorStore())
    results = retriever.retrieve_aspect_reviews("restaurant-a", "ambience", top_k=2)

    assert [review["review_id"] for review in results] == ["base-1", "variant-1"]
    assert all(review["restaurant_id"] == "restaurant-a" for review in results)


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
