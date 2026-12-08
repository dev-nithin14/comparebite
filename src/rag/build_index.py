"""Build and verify the persistent ChromaDB vector index for CompareBite."""

from __future__ import annotations

import logging
import time
from pathlib import Path
from typing import Any

import pandas as pd

from src.rag.chunking import load_and_chunk_reviews
from src.rag.retriever import ReviewRetriever
from src.rag.vector_store import DEFAULT_CHROMA_DIR, DEFAULT_COLLECTION_NAME, ReviewVectorStore

logger = logging.getLogger(__name__)


def get_existing_ids(store: ReviewVectorStore, page_size: int = 10000) -> set[str]:
    """Fetch all existing IDs from ChromaDB using pagination to avoid SQLite variable limits."""
    total = store.count()
    existing: set[str] = set()
    offset = 0
    while offset < total:
        batch = store._collection.get(include=[], limit=page_size, offset=offset)
        ids = batch.get("ids") or []
        if not ids:
            break
        existing.update(ids)
        offset += len(ids)
    return existing


def build_vector_index(
    parquet_path: Path | str = Path("data/processed/structured_reviews.parquet"),
    persist_dir: Path | str = DEFAULT_CHROMA_DIR,
    collection_name: str = DEFAULT_COLLECTION_NAME,
    batch_size: int = 1024,
    upsert_batch_size: int = 128,
) -> dict[str, Any]:
    """Load structured reviews, chunk them, and upsert into persistent ChromaDB."""
    start_time = time.time()
    logger.info("Loading and chunking reviews from %s...", parquet_path)
    chunks = load_and_chunk_reviews(parquet_path=parquet_path)
    total_chunks = len(chunks)
    logger.info("Generated %d review chunks.", total_chunks)

    store = ReviewVectorStore(persist_dir=persist_dir, collection_name=collection_name)
    initial_count = store.count()
    logger.info("Existing records in ChromaDB: %d", initial_count)

    # Skip already-indexed chunk_ids (paginated to handle >32k records safely)
    if initial_count > 0:
        existing_ids = get_existing_ids(store)
        pending_chunks = [c for c in chunks if str(c["chunk_id"]) not in existing_ids]
        logger.info("Resuming: %d already indexed, %d remaining.", len(existing_ids), len(pending_chunks))
    else:
        pending_chunks = chunks

    # Benchmark-proven optimization: sort pending chunks by length to minimize ONNX padding
    pending_chunks.sort(key=lambda c: len(str(c["chunk_text"])))

    # Process in outer batches to log progress clearly
    total_processed = 0
    total_pending = len(pending_chunks)
    for i in range(0, total_pending, batch_size):
        batch = pending_chunks[i : i + batch_size]
        store.upsert_chunks(batch, batch_size=upsert_batch_size)
        total_processed += len(batch)
        if total_processed % (batch_size * 5) == 0 or total_processed == total_pending:
            elapsed = time.time() - start_time
            rate = total_processed / elapsed if elapsed > 0 else 0.0
            logger.info(
                "Indexed %d / %d remaining chunks (%.1f%%) in %.1fs (%.1f chunks/s)",
                total_processed,
                total_pending,
                (total_processed / total_pending) * 100.0 if total_pending else 100.0,
                elapsed,
                rate,
            )

    final_count = store.count()
    elapsed_total = time.time() - start_time
    logger.info(
        "Vector index build complete. Final ChromaDB count: %d (elapsed: %.1fs)",
        final_count,
        elapsed_total,
    )
    return {
        "total_chunks_created": total_chunks,
        "initial_count": initial_count,
        "final_count": final_count,
        "elapsed_seconds": round(elapsed_total, 2),
    }


def verify_multi_restaurant_retrieval(
    restaurants_path: Path | str = Path("data/processed/restaurants.parquet"),
    persist_dir: Path | str = DEFAULT_CHROMA_DIR,
    collection_name: str = DEFAULT_COLLECTION_NAME,
    sample_names: list[str] | None = None,
) -> list[dict[str, Any]]:
    """Verify semantic retrieval across multiple restaurants in the built index."""
    restaurants_df = pd.read_parquet(restaurants_path)
    store = ReviewVectorStore(persist_dir=persist_dir, collection_name=collection_name)
    retriever = ReviewRetriever(vector_store=store)

    if sample_names is None:
        # Pick top 3 restaurants by votes
        top_df = restaurants_df.sort_values(by="votes", ascending=False).head(3)
        targets = [(str(r.restaurant_id), str(r.name)) for r in top_df.itertuples(index=False)]
    else:
        targets = []
        for name in sample_names:
            m = restaurants_df[restaurants_df["name_normalized"] == name.strip().lower()]
            if not m.empty:
                r = m.iloc[0]
                targets.append((str(r["restaurant_id"]), str(r["name"])))

    results_summary: list[dict[str, Any]] = []
    for rid, rname in targets:
        hits = retriever.retrieve_for_restaurant(rid, "food quality service ambience", top_k=3)
        isolated = all(h["restaurant_id"] == rid for h in hits)
        results_summary.append(
            {
                "restaurant_id": rid,
                "restaurant_name": rname,
                "retrieved_count": len(hits),
                "strictly_isolated": isolated,
                "sample_review": hits[0]["review_text"][:120] if hits else None,
            }
        )
    return results_summary


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s: %(message)s")
    stats = build_vector_index()
    print("Index stats:", stats)
    verification = verify_multi_restaurant_retrieval()
    print("Verification:", verification)


if __name__ == "__main__":
    main()
