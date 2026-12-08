"""Tests for ComparisonService."""

from pathlib import Path

import pandas as pd

from src.comparison.comparison_service import ComparisonService
from src.guardrails.evidence import INSUFFICIENT_WINNER_MSG
from src.rag.retriever import ReviewRetriever
from src.rag.vector_store import ReviewVectorStore


class _DeterministicEmbeddingModel:
    """Small local embedding stub so tests never need a network model download."""

    def embed_documents(self, texts, batch_size=128):
        return [self.embed_query(text) for text in texts]

    def embed_query(self, text):
        vector = [0.0] * 16
        for token in text.lower().split():
            vector[sum(token.encode("utf-8")) % len(vector)] += 1.0
        return vector


class _EvidenceOnlyRetriever:
    def retrieve_aspect_reviews(self, restaurant_id, aspect, top_k=4):
        return [{
            "review_id": f"{restaurant_id}-{aspect}",
            "review_text": f"{aspect} was good.",
            "review_rating": "Rated 4.0",
            "restaurant_id": restaurant_id,
        }]

    def retrieve_for_restaurant(self, restaurant_id, query, top_k=5):
        return []


class _MustNotGenerateLLM:
    is_available = True

    def generate(self, prompt):
        raise AssertionError("comparison conclusions must not use unverified LLM output")


def test_comparison_service_side_by_side_and_insufficient_evidence(tmp_path: Path):
    restaurants = pd.DataFrame(
        [
            {
                "restaurant_id": "ra",
                "name": "Mane Thindi",
                "name_normalized": "mane thindi",
                "location": "Jayanagar",
                "cuisines": "South Indian",
                "rest_type": "Quick Bites",
                "rate": 4.5,
                "votes": 500,
                "approx_cost_for_two": 200.0,
            },
            {
                "restaurant_id": "rb",
                "name": "Tiny Cafe",
                "name_normalized": "tiny cafe",
                "location": "Jayanagar",
                "cuisines": "Cafe",
                "rest_type": "Cafe",
                "rate": 4.0,
                "votes": 10,
                "approx_cost_for_two": 300.0,
            },
        ]
    )

    model = _DeterministicEmbeddingModel()
    store = ReviewVectorStore(persist_dir=tmp_path / "chroma_comp", embedding_model=model)
    store.upsert_chunks(
        [
            {
                "chunk_id": "c1",
                "chunk_text": "Great masala dosa and fresh food.",
                "restaurant_id": "ra",
                "restaurant_name": "Mane Thindi",
                "source_record_id": "r1",
                "review_rating": "Rated 5.0",
                "cuisines": "South Indian",
                "location": "Jayanagar",
            },
            {
                "chunk_id": "c2",
                "chunk_text": "Fast service and friendly staff.",
                "restaurant_id": "ra",
                "restaurant_name": "Mane Thindi",
                "source_record_id": "r2",
                "review_rating": "Rated 4.0",
                "cuisines": "South Indian",
                "location": "Jayanagar",
            },
            {
                "chunk_id": "c3",
                "chunk_text": "Affordable price and good value for money.",
                "restaurant_id": "ra",
                "restaurant_name": "Mane Thindi",
                "source_record_id": "r3",
                "review_rating": "Rated 4.5",
                "cuisines": "South Indian",
                "location": "Jayanagar",
            },
            {
                "chunk_id": "c4",
                "chunk_text": "Okay coffee.",
                "restaurant_id": "rb",
                "restaurant_name": "Tiny Cafe",
                "source_record_id": "r4",
                "review_rating": "Rated 3.0",
                "cuisines": "Cafe",
                "location": "Jayanagar",
            },
        ]
    )

    service = ComparisonService(restaurants, ReviewRetriever(store))

    # Missing restaurant
    missing = service.compare("Mane Thindi", "Non Existent")
    assert "error" in missing

    # Reject a self-comparison rather than returning duplicated evidence.
    same = service.compare("Mane Thindi", "Mane Thindi")
    assert "validation_error" in same

    # The fallback conclusion must read the retrieved evidence shape used by
    # comparison analysis (all_reviews), without inventing a review_count key.
    meta = service._find_restaurant(name="Mane Thindi")
    extractive = service._build_extractive_conclusion(
        meta,
        {"dimensions": {}, "all_reviews": [{"review_id": "r1"}]},
        meta,
        {"dimensions": {}, "all_reviews": [{"review_id": "r2"}]},
    )
    assert "1 retrieved review(s)" in extractive

    # Insufficient reviews for Tiny Cafe -> INSUFFICIENT_WINNER_MSG
    res = service.compare("Mane Thindi", "Tiny Cafe")
    assert res["conclusion"] == INSUFFICIENT_WINNER_MSG
    assert res["recommendation"]["status"] == "insufficient_evidence"
    assert res["recommendation"]["winner"] is None
    assert len(res["warnings"]) == 1
    assert res["restaurant_a"]["dimensions"]["food"]["evidence"]


def test_comparison_conclusion_stays_evidence_grounded_when_llm_is_configured():
    restaurants = pd.DataFrame([
        {"restaurant_id": "ra", "name": "A", "name_normalized": "a", "rate": 4.0, "votes": 10},
        {"restaurant_id": "rb", "name": "B", "name_normalized": "b", "rate": 4.0, "votes": 10},
    ])
    service = ComparisonService(
        restaurants,
        _EvidenceOnlyRetriever(),
        llm_client=_MustNotGenerateLLM(),
    )

    result = service.compare("A", "B")

    assert "conclusion" in result
    assert result["recommendation"]["status"] == "close_call"
    assert result["recommendation"]["winner"] is None
    assert "not a complete or statistically representative sample" in result["conclusion"]


def test_comparison_recommends_higher_rating_when_review_evidence_is_sufficient():
    restaurants = pd.DataFrame([
        {"restaurant_id": "ra", "name": "A", "name_normalized": "a", "rate": 4.1, "votes": 20},
        {"restaurant_id": "rb", "name": "B", "name_normalized": "b", "rate": 4.5, "votes": 30},
    ])
    service = ComparisonService(restaurants, _EvidenceOnlyRetriever())

    result = service.compare("A", "B")

    assert result["recommendation"]["status"] == "recommended"
    assert result["recommendation"]["winner"] == {
        "restaurant_id": "rb",
        "name": "B",
        "rate": 4.5,
    }
    assert result["recommendation"]["rating_gap"] == 0.4
