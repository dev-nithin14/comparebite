"""Tests for per-review chunking and vector store compatibility."""

from pathlib import Path

import pandas as pd

from src.rag.chunking import chunk_reviews_dataframe, split_review_text
from src.rag.embeddings import EmbeddingModel
from src.rag.vector_store import ReviewVectorStore


def test_split_review_text_short_and_long():
    short = "Great masala dosa and filter coffee."
    assert split_review_text(short, max_chars=500) == [short]

    long_review = " ".join([f"Sentence number {i} about food and service." for i in range(25)])
    parts = split_review_text(long_review, max_chars=200, overlap=40)
    assert len(parts) > 1
    assert all(len(p) <= 200 for p in parts)


def test_chunk_reviews_dataframe_preserves_metadata_and_deduplicates():
    df = pd.DataFrame(
        [
            {
                "source_record_id": "rev_1",
                "restaurant_id": "rest_a",
                "restaurant_name": "Mane Thindi",
                "review_text": "Crispy masala dosa.",
                "review_rating": "Rated 5.0",
                "location": "Jayanagar",
                "cuisines": "South Indian",
            },
            # Duplicate of the exact same review
            {
                "source_record_id": "rev_1",
                "restaurant_id": "rest_a",
                "restaurant_name": "Mane Thindi",
                "review_text": "Crispy masala dosa.",
                "review_rating": "Rated 5.0",
                "location": "Jayanagar",
                "cuisines": "South Indian",
            },
            {
                "source_record_id": "rev_2",
                "restaurant_id": "rest_b",
                "restaurant_name": "Toit",
                "review_text": "Great ambience.",
                "review_rating": "Rated 4.5",
                "location": "Indiranagar",
                "cuisines": "Continental",
            },
        ]
    )

    chunks = chunk_reviews_dataframe(df)
    assert len(chunks) == 2
    assert chunks[0]["restaurant_id"] == "rest_a"
    assert chunks[0]["source_record_id"] == "rev_1"
    assert chunks[1]["restaurant_id"] == "rest_b"


def test_chunking_compatible_with_vector_store(tmp_path: Path):
    df = pd.DataFrame(
        [
            {
                "source_record_id": "rev_1",
                "restaurant_id": "rest_a",
                "restaurant_name": "Mane Thindi",
                "review_text": "Crispy masala dosa and fast breakfast service.",
                "review_rating": "Rated 5.0",
                "location": "Jayanagar",
                "cuisines": "South Indian",
            }
        ]
    )
    chunks = chunk_reviews_dataframe(df)
    store = ReviewVectorStore(persist_dir=tmp_path / "chroma_chk", embedding_model=EmbeddingModel())
    upserted = store.upsert_chunks(chunks)
    assert upserted == 1
    results = store.query_restaurant_reviews("rest_a", "masala dosa", top_k=1)
    assert len(results) == 1
    assert results[0]["metadata"]["review_id"] == "rev_1"
