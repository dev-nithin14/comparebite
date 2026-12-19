"""ChromaDB persistent vector store for CompareBite review chunks."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

import chromadb

from src.rag.embeddings import EmbeddingModel

logger = logging.getLogger(__name__)

DEFAULT_CHROMA_DIR = Path("data/chroma_db")
DEFAULT_COLLECTION_NAME = "comparebite_reviews"


class ReviewVectorStore:
    """Manages persistent ChromaDB storage and metadata-filtered retrieval."""

    def __init__(
        self,
        persist_dir: Path | str = DEFAULT_CHROMA_DIR,
        collection_name: str = DEFAULT_COLLECTION_NAME,
        embedding_model: EmbeddingModel | None = None,
        existing_only: bool = False,
    ) -> None:
        self.persist_dir = Path(persist_dir)
        if existing_only:
            if collection_name != DEFAULT_COLLECTION_NAME:
                raise ValueError(
                    f"Existing-only mode requires collection '{DEFAULT_COLLECTION_NAME}'."
                )
            if not self.persist_dir.is_dir():
                raise FileNotFoundError(
                    f"ChromaDB directory does not exist: {self.persist_dir}"
                )
            if not (self.persist_dir / "chroma.sqlite3").is_file():
                raise FileNotFoundError(
                    f"ChromaDB database file 'chroma.sqlite3' does not exist in {self.persist_dir}."
                )
        else:
            self.persist_dir.mkdir(parents=True, exist_ok=True)
        self.collection_name = collection_name
        self.existing_only = existing_only
        self.embedding_model = embedding_model or EmbeddingModel()
        self._client = chromadb.PersistentClient(path=str(self.persist_dir))
        if self.existing_only:
            try:
                self._collection = self._client.get_collection(name=self.collection_name)
            except chromadb.errors.NotFoundError as exc:
                raise LookupError(
                    f"ChromaDB collection '{self.collection_name}' does not exist "
                    f"in {self.persist_dir}."
                ) from exc
        else:
            self._collection = self._client.get_or_create_collection(
                name=self.collection_name,
                metadata={"hnsw:space": "cosine"},
            )

    def count(self) -> int:
        """Return total number of stored review chunks."""
        return self._collection.count()

    def upsert_chunks(self, chunks: list[dict[str, Any]], batch_size: int = 128) -> int:
        """Upsert review chunks idempotently (avoids duplicate insertion on rebuild).

        Each chunk dict should contain:
          - chunk_id (str)
          - chunk_text (str)
          - restaurant_id (str)
          - restaurant_name (str)
          - source_record_id (str)
          - review_rating (str | None)
          - cuisines (str | None)
          - location (str | None)
        """
        if self.existing_only:
            raise RuntimeError("Cannot upsert chunks when the vector store is opened existing-only.")
        if not chunks:
            return 0

        total_upserted = 0
        for i in range(0, len(chunks), batch_size):
            batch = chunks[i : i + batch_size]
            ids = [str(c["chunk_id"]) for c in batch]
            documents = [str(c["chunk_text"]) for c in batch]
            embeddings = self.embedding_model.embed_documents(documents, batch_size=batch_size)
            metadatas = [
                {
                    "restaurant_id": str(c["restaurant_id"]),
                    "restaurant_name": str(c["restaurant_name"]),
                    "review_id": str(c["source_record_id"]),
                    "review_text_ref": str(c["chunk_text"])[:200],
                    "review_rating": str(c.get("review_rating") or ""),
                    "cuisines": str(c.get("cuisines") or ""),
                    "location": str(c.get("location") or ""),
                }
                for c in batch
            ]
            self._collection.upsert(
                ids=ids,
                documents=documents,
                embeddings=embeddings,
                metadatas=metadatas,
            )
            total_upserted += len(batch)

        logger.info("Upserted %d chunks into collection '%s'.", total_upserted, self.collection_name)
        return total_upserted

    def query_restaurant_reviews(
        self,
        restaurant_id: str,
        query: str,
        top_k: int = 5,
    ) -> list[dict[str, Any]]:
        """Retrieve top-k review chunks strictly filtered to a single restaurant_id."""
        query_vec = self.embedding_model.embed_query(query)
        results = self._collection.query(
            query_embeddings=[query_vec],
            n_results=top_k,
            where={"restaurant_id": restaurant_id},
        )
        ids = results.get("ids", [[]])[0]
        docs = results.get("documents", [[]])[0]
        metas = results.get("metadatas", [[]])[0]
        dists = results.get("distances", [[]])[0]

        items: list[dict[str, Any]] = []
        for cid, doc, meta, dist in zip(ids, docs, metas, dists):
            items.append(
                {
                    "chunk_id": cid,
                    "review_text": doc,
                    "metadata": meta,
                    "distance": dist,
                }
            )
        return items
