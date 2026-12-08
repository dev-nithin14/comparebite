"""Embedding generation using FastEmbed (BAAI/bge-small-en-v1.5)."""

from __future__ import annotations

import logging
import os
from typing import Iterable

from fastembed import TextEmbedding

logger = logging.getLogger(__name__)

DEFAULT_MODEL_NAME = "BAAI/bge-small-en-v1.5"


class EmbeddingModel:
    """Wrapper around FastEmbed TextEmbedding for local CPU inference."""

    def __init__(
        self,
        model_name: str = DEFAULT_MODEL_NAME,
        threads: int | None = None,
    ) -> None:
        self.model_name = model_name
        self.threads = threads if threads is not None else os.cpu_count()
        logger.info("Initializing FastEmbed model: %s (threads=%s)", model_name, self.threads)
        self._model = TextEmbedding(model_name=model_name, threads=self.threads)

    def embed_documents(self, texts: Iterable[str], batch_size: int = 64) -> list[list[float]]:
        """Generate embeddings for a sequence of document texts."""
        text_list = [str(t) for t in texts]
        if not text_list:
            return []
        embeddings = list(self._model.embed(text_list, batch_size=batch_size))
        return [vec.tolist() for vec in embeddings]

    def embed_query(self, query: str) -> list[float]:
        """Generate an embedding for a single search query."""
        vectors = list(self._model.embed([query]))
        return vectors[0].tolist()
