"""
Per-user FAISS vector store: create, load, save, upsert, search, delete.

Fixes applied:
  - Full [FAISS_SAVE] and [FAISS_LOAD] logging
  - Score normalised as cosine-style: 1/(1+dist) — clearly documented
  - Index dimension mismatch guard with warning
  - Metadata/vector count sync assertion on load
"""
from __future__ import annotations
import os
import json
import logging
import uuid
from pathlib import Path
from threading import Lock

import faiss
import numpy as np

from backend.config import settings

logger = logging.getLogger(__name__)

# Thread safety for FAISS operations
_store_locks: dict[str, Lock] = {}


def _get_lock(user_id: str) -> Lock:
    if user_id not in _store_locks:
        _store_locks[user_id] = Lock()
    return _store_locks[user_id]


def _user_index_path(user_id: str) -> Path:
    path = Path(settings.FAISS_INDEX_DIR) / user_id
    path.mkdir(parents=True, exist_ok=True)
    return path


def _meta_path(user_id: str) -> Path:
    return _user_index_path(user_id) / "metadata.json"


def _index_path(user_id: str) -> Path:
    return _user_index_path(user_id) / "index.faiss"


class UserVectorStore:
    """Manages FAISS index and metadata for a single user."""

    def __init__(self, user_id: str):
        self.user_id = user_id
        self.lock = _get_lock(user_id)
        self.index: faiss.IndexFlatL2 | None = None
        self.metadata: list[dict] = []  # parallel to FAISS vectors
        self.dim: int = 768  # default for nomic-embed-text
        self._load()

    def _load(self):
        idx_path = _index_path(self.user_id)
        meta_path = _meta_path(self.user_id)
        logger.info("[FAISS_LOAD] user=%s — checking index at %s", self.user_id, idx_path)

        if idx_path.exists() and meta_path.exists():
            try:
                self.index = faiss.read_index(str(idx_path))
                with open(meta_path, "r") as f:
                    self.metadata = json.load(f)
                self.dim = self.index.d

                ntotal = self.index.ntotal
                nmeta = len(self.metadata)
                logger.info(
                    "[FAISS_LOAD] OK — user=%s vectors=%d dim=%d metadata_entries=%d",
                    self.user_id, ntotal, self.dim, nmeta,
                )

                if ntotal != nmeta:
                    logger.warning(
                        "[FAISS_LOAD] MISMATCH — vectors=%d vs metadata=%d for user=%s. "
                        "Trimming metadata to match.",
                        ntotal, nmeta, self.user_id,
                    )
                    self.metadata = self.metadata[:ntotal]

            except Exception as e:
                logger.warning("[FAISS_LOAD] Failed to load, starting fresh: %s", e)
                self.index = None
                self.metadata = []
        else:
            logger.info(
                "[FAISS_LOAD] No existing index for user=%s (fresh start)", self.user_id
            )

    def _save(self):
        if self.index is None:
            return
        idx_path = _index_path(self.user_id)
        meta_path = _meta_path(self.user_id)
        faiss.write_index(self.index, str(idx_path))
        with open(meta_path, "w") as f:
            json.dump(self.metadata, f)
        logger.info(
            "[FAISS_SAVE] user=%s — saved vectors=%d dim=%d to %s",
            self.user_id, self.index.ntotal, self.dim, idx_path,
        )

    def _ensure_index(self, dim: int):
        if self.index is None or self.index.d != dim:
            if self.index is not None and self.index.d != dim:
                logger.warning(
                    "[FAISS_SAVE] Dimension mismatch! Existing=%d New=%d — rebuilding index.",
                    self.index.d, dim,
                )
                self.metadata = []
            self.index = faiss.IndexFlatL2(dim)
            self.dim = dim
            logger.info("[FAISS_SAVE] Created new FAISS IndexFlatL2 dim=%d", dim)

    def add_chunks(
        self,
        chunks: list[dict],
        embeddings: list[list[float]],
        document_id: str,
        doc_name: str,
    ):
        """Add document chunks with their embeddings."""
        logger.info(
            "[FAISS_SAVE] Adding %d chunks for doc_id=%s doc_name=%r user=%s",
            len(chunks), document_id, doc_name, self.user_id,
        )
        with self.lock:
            if not embeddings:
                logger.warning("[FAISS_SAVE] No embeddings to add — skipping.")
                return
            dim = len(embeddings[0])
            self._ensure_index(dim)

            vectors = np.array(embeddings, dtype=np.float32)
            self.index.add(vectors)  # type: ignore

            for i, (chunk, emb) in enumerate(zip(chunks, embeddings)):
                meta = {
                    "document_id": document_id,
                    "document_name": doc_name,
                    "content": chunk["content"],
                    "chunk_index": chunk["metadata"].get("chunk_index", i),
                    "paragraph": chunk["metadata"].get("paragraph"),
                    "page": chunk["metadata"].get("page"),
                }
                self.metadata.append(meta)

            self._save()
            logger.info(
                "[FAISS_SAVE] Total vectors in index now: %d", self.index.ntotal
            )

    def search(self, query_embedding: list[float], k: int = 5) -> list[dict]:
        """Search for top-k similar chunks. Returns chunks with score in [0,1]."""
        with self.lock:
            if self.index is None or self.index.ntotal == 0:
                logger.warning(
                    "[RETRIEVAL] FAISS index empty or None for user=%s", self.user_id
                )
                return []

            vec = np.array([query_embedding], dtype=np.float32)
            actual_k = min(k, self.index.ntotal)
            distances, indices = self.index.search(vec, actual_k)

            results = []
            for dist, idx in zip(distances[0], indices[0]):
                if idx < 0 or idx >= len(self.metadata):
                    continue
                result = self.metadata[idx].copy()
                # Convert L2 distance to a 0-1 similarity score
                # Lower L2 distance = higher score
                result["score"] = float(1.0 / (1.0 + dist))
                results.append(result)

            logger.debug(
                "[RETRIEVAL] FAISS search k=%d actual_k=%d returned=%d results",
                k, actual_k, len(results),
            )
            return results

    def delete_document(self, document_id: str):
        """Remove all chunks belonging to a document and rebuild index."""
        with self.lock:
            if not self.metadata:
                return

            keep_indices = [
                i for i, m in enumerate(self.metadata)
                if m["document_id"] != document_id
            ]
            if len(keep_indices) == len(self.metadata):
                logger.info(
                    "[FAISS_SAVE] delete_document: doc_id=%s not found in index",
                    document_id,
                )
                return

            removed = len(self.metadata) - len(keep_indices)
            logger.info(
                "[FAISS_SAVE] delete_document: removing %d chunks for doc_id=%s",
                removed, document_id,
            )

            if not keep_indices:
                self.index = None
                self.metadata = []
                for p in [_index_path(self.user_id), _meta_path(self.user_id)]:
                    p.unlink(missing_ok=True)
                logger.info("[FAISS_SAVE] Index cleared (no remaining documents)")
                return

            # Rebuild index with remaining vectors
            all_vectors = np.zeros((self.index.ntotal, self.dim), dtype=np.float32)
            self.index.reconstruct_n(0, self.index.ntotal, all_vectors)

            kept_vectors = all_vectors[keep_indices]
            new_index = faiss.IndexFlatL2(self.dim)
            new_index.add(kept_vectors)
            self.index = new_index
            self.metadata = [self.metadata[i] for i in keep_indices]
            self._save()

    def get_stats(self) -> dict:
        total = self.index.ntotal if self.index else 0
        docs = set(m["document_id"] for m in self.metadata)
        return {"total_vectors": total, "total_documents": len(docs)}


# Global cache of user stores
_user_stores: dict[str, UserVectorStore] = {}
_cache_lock = Lock()


def get_user_store(user_id: str) -> UserVectorStore:
    with _cache_lock:
        if user_id not in _user_stores:
            logger.info("[FAISS_LOAD] Creating/loading store for user=%s", user_id)
            _user_stores[user_id] = UserVectorStore(user_id)
        return _user_stores[user_id]


def invalidate_user_store(user_id: str) -> None:
    """Force reload of a user's store from disk (e.g. after external write)."""
    with _cache_lock:
        if user_id in _user_stores:
            del _user_stores[user_id]
            logger.info("[FAISS_LOAD] Invalidated cached store for user=%s", user_id)
