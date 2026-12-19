"""Tests for ComparisonService."""

from pathlib import Path

import pandas as pd

from src.comparison.comparison_service import (
    DIMENSION_COMPLAINT_QUERIES,
    ComparisonService,
)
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
        evidence = {
            "food": "The food was good.",
            "service": "The service was good.",
            "ambience": "The ambience was good.",
            "value": "The price was good value for money.",
        }
        return [{
            "review_id": f"{restaurant_id}-{aspect}",
            "review_text": evidence[aspect],
            "review_rating": "Rated 4.0",
            "restaurant_id": restaurant_id,
        }]

    def retrieve_for_restaurant(self, restaurant_id, query, top_k=5):
        return []


class _CategoryEvidenceRetriever:
    def __init__(self, aspect_results):
        self.aspect_results = aspect_results
        self.probe_queries = []

    def retrieve_aspect_reviews(self, restaurant_id, aspect, top_k=4):
        return self.aspect_results[aspect]

    def retrieve_for_restaurant(self, restaurant_id, query, top_k=5):
        self.probe_queries.append(query)
        return [
            {
                "review_id": "delivery-only",
                "chunk_id": "delivery-only-chunk",
                "review_text": "Zomato delivery was super fast.",
                "review_rating": "Rated 5.0",
                "restaurant_id": restaurant_id,
            },
            {
                "review_id": "generic-complaint",
                "chunk_id": "generic-complaint-chunk",
                "review_text": "The experience was bad.",
                "review_rating": "Rated 2.0",
                "restaurant_id": restaurant_id,
            },
        ]


class _FakeComparisonLLM:
    is_available = True

    def __init__(self, conclusion='{"conclusion":"Evidence-based comparison."}'):
        self.conclusion = conclusion
        self.calls = []

    def generate_json(self, prompt, system_prompt, max_tokens=400):
        self.calls.append((prompt, system_prompt, max_tokens))
        return self.conclusion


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


def test_comparison_filters_each_dimension_and_deduplicates_exact_text():
    repeated_long_review = (
        "The coffee is rich and smooth, and the masala dosa is crisp. "
        "The dining room gets crowded in the evening, but the staff are quick."
    )
    near_duplicate_long_review = (
        "The coffee is rich and smooth, and the masala dosa is crisp. "
        "The dining room gets crowded in the evening, but the staff are very quick."
    )
    food_and_ambience = {
        "review_id": "food-ambience",
        "chunk_id": "chunk-food-ambience",
        "review_text": "Food tastes good; the ambience is crowded.",
        "review_rating": "Rated 4.0",
        "restaurant_id": "ra",
    }
    long_review = {
        "review_id": "long-review-original",
        "chunk_id": "long-review-original-chunk",
        "review_text": repeated_long_review,
        "review_rating": "Rated 4.0",
        "restaurant_id": "ra",
    }
    near_duplicate_long_review_record = {
        **long_review,
        "review_id": "long-review-near-duplicate",
        "chunk_id": "long-review-near-duplicate-chunk",
        "review_text": near_duplicate_long_review,
    }
    duplicate_text = {
        **food_and_ambience,
        "review_id": "duplicate-source-id",
        "chunk_id": "duplicate-chunk-id",
        "review_text": "  FOOD tastes good, the ambience is crowded! ",
    }
    multi_aspect = {
        "review_id": "multi-aspect",
        "chunk_id": "chunk-multi-aspect",
        "review_text": "The waiter was rude, the food was cold, and the room was noisy.",
        "review_rating": "Rated 2.0",
        "restaurant_id": "ra",
    }
    aspect_results = {
        "food": [
            food_and_ambience,
            duplicate_text,
            long_review,
            near_duplicate_long_review_record,
            {"review_id": "place-only", "review_text": "A lovely place.", "restaurant_id": "ra"},
            multi_aspect,
        ],
        "service": [
            multi_aspect,
            {
                "review_id": "service-only",
                "chunk_id": "chunk-service-only",
                "review_text": "The staff provided excellent service.",
                "review_rating": "Rated 5.0",
                "restaurant_id": "ra",
            },
        ],
        "ambience": [food_and_ambience, multi_aspect],
        "value": [
            {
                "review_id": "value-only",
                "chunk_id": "chunk-value-only",
                "review_text": "The meal was affordable and good value for money.",
                "review_rating": "Rated 4.0",
                "restaurant_id": "ra",
            }
        ],
    }
    retriever = _CategoryEvidenceRetriever(aspect_results)
    service = ComparisonService(pd.DataFrame(), retriever)

    result = service._analyze_restaurant_dimensions("ra")
    dimensions = result["dimensions"]

    assert [r["review_id"] for r in dimensions["food"]["evidence"]] == [
        "food-ambience",
        "long-review-original",
        "multi-aspect",
    ]
    assert [r["review_id"] for r in dimensions["service"]["evidence"]] == [
        "multi-aspect",
        "service-only",
    ]
    assert [r["review_id"] for r in dimensions["ambience"]["evidence"]] == [
        "food-ambience",
        "multi-aspect",
    ]
    assert [r["review_id"] for r in dimensions["value"]["evidence"]] == ["value-only"]
    assert dimensions["food"]["positive_feedback"][0]["review_id"] == "food-ambience"
    assert dimensions["food"]["negative_feedback"][0]["review_id"] == "multi-aspect"
    assert dimensions["service"]["positive_feedback"][0]["review_id"] == "service-only"
    assert dimensions["service"]["negative_feedback"][0]["review_id"] == "multi-aspect"
    assert all(r["review_id"] != "delivery-only" for d in dimensions.values() for r in d["evidence"])
    assert all(r["review_id"] != "generic-complaint" for d in dimensions.values() for r in d["evidence"])
    assert set(retriever.probe_queries) == set(DIMENSION_COMPLAINT_QUERIES.values())
    assert {r["review_id"] for r in result["all_reviews"]} == {
        "food-ambience",
        "long-review-original",
        "multi-aspect",
        "service-only",
        "value-only",
    }
    assert duplicate_text["review_id"] == "duplicate-source-id"
    assert near_duplicate_long_review_record["review_id"] == "long-review-near-duplicate"
    assert {r["review_id"] for r in result["all_reviews"]}.isdisjoint(
        {"long-review-near-duplicate"}
    )


def test_comparison_uses_grouped_llm_conclusion_without_llm_winner():
    restaurants = pd.DataFrame([
        {"restaurant_id": "ra", "name": "A", "name_normalized": "a", "rate": 4.0, "votes": 10},
        {"restaurant_id": "rb", "name": "B", "name_normalized": "b", "rate": 4.0, "votes": 10},
    ])
    llm = _FakeComparisonLLM()
    service = ComparisonService(restaurants, _EvidenceOnlyRetriever(), llm_client=llm)

    result = service.compare("A", "B")

    assert result["conclusion"] == "Evidence-based comparison."
    assert result["conclusion_source"] == "llm"
    assert result["recommendation"]["status"] == "close_call"
    assert result["recommendation"]["winner"] is None
    prompt = llm.calls[0][0]
    assert "Food evidence" in prompt
    assert "Service evidence" in prompt
    assert "Ambience evidence" in prompt
    assert "Value evidence" in prompt
    assert "Do not name a winner" in prompt


def test_comparison_skips_llm_when_evidence_is_insufficient():
    restaurants = pd.DataFrame([
        {"restaurant_id": "ra", "name": "A", "name_normalized": "a", "rate": 4.0, "votes": 10},
        {"restaurant_id": "rb", "name": "B", "name_normalized": "b", "rate": 4.0, "votes": 10},
    ])
    llm = _FakeComparisonLLM()
    service = ComparisonService(restaurants, _CategoryEvidenceRetriever({
        "food": [], "service": [], "ambience": [], "value": [],
    }), llm_client=llm)

    result = service.compare("A", "B")

    assert result["conclusion"] == INSUFFICIENT_WINNER_MSG
    assert result["conclusion_source"] == "extractive_fallback"
    assert not llm.calls


def test_comparison_falls_back_when_llm_fails_or_returns_invalid_json():
    restaurants = pd.DataFrame([
        {"restaurant_id": "ra", "name": "A", "name_normalized": "a", "rate": 4.0, "votes": 10},
        {"restaurant_id": "rb", "name": "B", "name_normalized": "b", "rate": 4.0, "votes": 10},
    ])
    llm = _FakeComparisonLLM("not-json")
    service = ComparisonService(restaurants, _EvidenceOnlyRetriever(), llm_client=llm)

    result = service.compare("A", "B")

    assert result["conclusion_source"] == "extractive_fallback"
    assert "not a complete or statistically representative sample" in result["conclusion"]
    assert result["recommendation"]["winner"] is None

    class _FailingLLM(_FakeComparisonLLM):
        def generate_json(self, prompt, system_prompt, max_tokens=400):
            raise RuntimeError("provider unavailable")

    failing = ComparisonService(restaurants, _EvidenceOnlyRetriever(), llm_client=_FailingLLM())
    fallback = failing.compare("A", "B")
    assert fallback["conclusion_source"] == "extractive_fallback"
    assert "not a complete or statistically representative sample" in fallback["conclusion"]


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
