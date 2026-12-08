"""Tests for embedding generation and ChromaDB vector store."""

from pathlib import Path

from src.rag.embeddings import EmbeddingModel
from src.rag.vector_store import ReviewVectorStore


def test_embedding_generation_and_vector_store_persistence(tmp_path: Path):
    model = EmbeddingModel()
    vecs = model.embed_documents(["Great masala dosa and filter coffee"])
    assert len(vecs) == 1
    assert len(vecs[0]) == 384

    chroma_dir = tmp_path / "chroma_test"
    store = ReviewVectorStore(persist_dir=chroma_dir, embedding_model=model)

    chunks = [
        {
            "chunk_id": "chk_1",
            "chunk_text": "Amazing masala dosa and quick breakfast service.",
            "restaurant_id": "rest_a",
            "restaurant_name": "Mane Thindi",
            "source_record_id": "rev_1",
            "review_rating": "Rated 5.0",
            "cuisines": "South Indian",
            "location": "Jayanagar",
        },
        {
            "chunk_id": "chk_2",
            "chunk_text": "Overpriced coffee and slow staff.",
            "restaurant_id": "rest_b",
            "restaurant_name": "Bengaluru Coffee House",
            "source_record_id": "rev_2",
            "review_rating": "Rated 2.0",
            "cuisines": "Cafe, South Indian",
            "location": "Jayanagar",
        },
    ]

    store.upsert_chunks(chunks)
    assert store.count() == 2

    # Idempotent rebuild: upserting same chunk_ids should not duplicate
    store.upsert_chunks(chunks)
    assert store.count() == 2

    # Persistence check: re-open from disk
    reloaded_store = ReviewVectorStore(persist_dir=chroma_dir, embedding_model=model)
    assert reloaded_store.count() == 2

    # Restaurant-specific retrieval: only rest_a returned
    results = reloaded_store.query_restaurant_reviews(
        restaurant_id="rest_a",
        query="breakfast masala dosa",
        top_k=5,
    )
    assert len(results) == 1
    assert results[0]["metadata"]["restaurant_id"] == "rest_a"
    assert results[0]["metadata"]["restaurant_name"] == "Mane Thindi"
