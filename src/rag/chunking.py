"""Per-review sentence-aware chunking for CompareBite."""

from __future__ import annotations

import hashlib
import re
from pathlib import Path
from typing import Any

import pandas as pd

SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?])\s+")


def split_review_text(
    text: str,
    max_chars: int = 500,
    overlap: int = 80,
) -> list[str]:
    """Split a single review into bounded chunks at sentence boundaries.

    Short/medium reviews (<= max_chars) are returned intact as a single chunk.
    """
    cleaned = text.strip()
    if not cleaned:
        return []
    if len(cleaned) <= max_chars:
        return [cleaned]

    sentences = SENTENCE_SPLIT_RE.split(cleaned)
    chunks: list[str] = []
    current = ""

    for sent in sentences:
        sent = sent.strip()
        if not sent:
            continue
        if len(sent) > max_chars:
            # Flush current buffer, then hard-split oversized sentence
            if current:
                chunks.append(current)
                current = ""
            start = 0
            step = max(1, max_chars - overlap)
            while start < len(sent):
                chunks.append(sent[start : start + max_chars])
                start += step
            continue

        candidate = f"{current} {sent}".strip() if current else sent
        if len(candidate) <= max_chars:
            current = candidate
        else:
            chunks.append(current)
            tail = current[-overlap:].strip() if overlap > 0 and len(current) > overlap else ""
            current = f"{tail} {sent}".strip() if tail else sent

    if current:
        chunks.append(current)

    return chunks


def chunk_reviews_dataframe(
    reviews_df: pd.DataFrame,
    max_chars: int = 500,
    overlap: int = 80,
) -> list[dict[str, Any]]:
    """Convert structured_reviews DataFrame into deduplicated RAG chunks.

    Each chunk retains restaurant_id, restaurant_name, source_record_id,
    review_rating, cuisines, and location, and never merges unrelated restaurants.
    """
    if reviews_df is None or reviews_df.empty:
        return []

    chunks: list[dict[str, Any]] = []
    seen_ids: set[str] = set()

    for row in reviews_df.itertuples(index=False):
        raw_text = getattr(row, "review_text", None)
        if raw_text is None or pd.isna(raw_text):
            continue
        text = str(raw_text).strip()
        if not text:
            continue

        rid = str(row.restaurant_id)
        rname = str(row.restaurant_name)
        src_id = str(row.source_record_id)
        rating = None if pd.isna(getattr(row, "review_rating", None)) else str(row.review_rating)
        cuisines = None if pd.isna(getattr(row, "cuisines", None)) else str(row.cuisines)
        location = None if pd.isna(getattr(row, "location", None)) else str(row.location)

        for idx, chunk_text in enumerate(split_review_text(text, max_chars=max_chars, overlap=overlap)):
            chunk_id = hashlib.sha1(f"{rid}::{src_id}::{idx}::{chunk_text}".encode("utf-8")).hexdigest()[:16]
            if chunk_id in seen_ids:
                continue
            seen_ids.add(chunk_id)
            chunks.append(
                {
                    "chunk_id": chunk_id,
                    "chunk_text": chunk_text,
                    "restaurant_id": rid,
                    "restaurant_name": rname,
                    "source_record_id": src_id,
                    "review_rating": rating,
                    "cuisines": cuisines,
                    "location": location,
                }
            )

    return chunks


def load_and_chunk_reviews(
    parquet_path: Path | str = Path("data/processed/structured_reviews.parquet"),
    max_chars: int = 500,
    overlap: int = 80,
    limit: int | None = None,
) -> list[dict[str, Any]]:
    """Load structured_reviews.parquet and return prepared RAG chunks."""
    df = pd.read_parquet(parquet_path)
    if limit is not None:
        df = df.head(limit)
    return chunk_reviews_dataframe(df, max_chars=max_chars, overlap=overlap)
