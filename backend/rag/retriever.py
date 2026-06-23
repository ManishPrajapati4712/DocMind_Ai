"""
Retriever: wraps UserVectorStore search with optional document filtering,
score thresholding, and deduplication.

Usage:
    from backend.rag.retriever import retrieve_chunks

    chunks = await retrieve_chunks(
        user_id="abc123",
        query="What is the refund policy?",
        k=5,
        document_ids=["doc-uuid-1"],   # optional – restrict to specific docs
        score_threshold=0.1,            # optional – drop low-relevance hits
    )
"""
from __future__ import annotations

import logging
from typing import Optional

from backend.rag.embedder import embed_query
from backend.rag.vector_store import get_user_store
from backend.config import settings

logger = logging.getLogger(__name__)


async def retrieve_chunks(
    user_id: str,
    query: str,
    k: int | None = None,
    document_ids: Optional[list[str]] = None,
    score_threshold: float = 0.0,
) -> list[dict]:
    """
    Embed *query* and return top-k relevant chunks from the user's vector store.

    Args:
        user_id:        Owner of the vector store.
        query:          Natural-language question to retrieve context for.
        k:              Number of chunks to return (defaults to settings.RETRIEVER_TOP_K).
        document_ids:   If provided, only return chunks from these document IDs.
        score_threshold: Minimum relevance score (0–1); chunks below this are dropped.

    Returns:
        List of chunk dicts, each containing at minimum:
            - content        (str)
            - document_id    (str)
            - document_name  (str)
            - score          (float, 0–1)
            - chunk_index    (int)
            - paragraph      (int | None)
            - page           (int | None)

    Raises:
        RuntimeError: if the embedding service is unavailable.
    """
    top_k = k or settings.RETRIEVER_TOP_K

    # ── 1. Embed the query ────────────────────────────────────────────────────
    query_vec = await embed_query(query)  # raises RuntimeError on failure

    # ── 2. Fetch candidates from FAISS ───────────────────────────────────────
    # Over-fetch when filtering by document so we still get enough results
    fetch_k = top_k * 3 if document_ids else top_k
    store = get_user_store(user_id)
    candidates = store.search(query_vec, k=fetch_k)

    # ── 3. Optional document-level filter ────────────────────────────────────
    if document_ids:
        doc_id_set = set(document_ids)
        candidates = [c for c in candidates if c.get("document_id") in doc_id_set]

    # ── 4. Score threshold filter ─────────────────────────────────────────────
    if score_threshold > 0.0:
        candidates = [c for c in candidates if c.get("score", 0.0) >= score_threshold]

    # ── 5. Deduplicate identical content (can happen with short docs) ─────────
    seen_content: set[str] = set()
    unique: list[dict] = []
    for chunk in candidates:
        fingerprint = chunk.get("content", "")[:120]
        if fingerprint not in seen_content:
            seen_content.add(fingerprint)
            unique.append(chunk)

    # ── 6. Trim to top_k and return ───────────────────────────────────────────
    results = unique[:top_k]
    logger.debug(
        "retrieve_chunks: user=%s query=%r → %d/%d chunks (k=%d, doc_filter=%s)",
        user_id,
        query[:60],
        len(results),
        len(candidates),
        top_k,
        document_ids,
    )
    return results


async def retrieve_for_documents(
    user_id: str,
    query: str,
    document_ids: list[str],
    k: int | None = None,
) -> list[dict]:
    """
    Convenience wrapper: retrieve chunks restricted to specific documents.

    Equivalent to calling retrieve_chunks with document_ids set.
    """
    return await retrieve_chunks(
        user_id=user_id,
        query=query,
        k=k,
        document_ids=document_ids,
    )


def get_retriever_stats(user_id: str) -> dict:
    """
    Return basic stats about the user's vector store without performing a search.

    Returns:
        {
            "total_vectors": int,
            "total_documents": int,
        }
    """
    store = get_user_store(user_id)
    return store.get_stats()
