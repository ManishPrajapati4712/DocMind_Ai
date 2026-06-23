"""
RAG Service: high-level interface between HTTP routes and the RAG pipeline.

Provides:
  - ask()            → non-streaming RAG answer dict
  - stream_ask()     → async generator of SSE strings
  - index_document() → embed & store a document in the vector store
  - delete_document()→ remove a document from the vector store
  - get_store_stats()→ quick stats about the user's index
"""
from __future__ import annotations

import asyncio
import logging
from typing import AsyncGenerator, Optional

from sqlalchemy.ext.asyncio import AsyncSession

from backend.rag.retriever import retrieve_chunks, get_retriever_stats
from backend.rag.qa_chain import answer_question, stream_answer
from backend.rag.chunker import chunk_text
from backend.rag.embedder import embed_texts
from backend.rag.vector_store import get_user_store
from backend.utils.text_extraction import extract_text, clean_text
from backend.config import settings

logger = logging.getLogger(__name__)


# ── Non-streaming answer ─────────────────────────────────────────────────────

async def ask(
    user_id: str,
    question: str,
    language: str = "en",
    k: int | None = None,
    document_ids: Optional[list[str]] = None,
) -> dict:
    """
    Run a full RAG pipeline and return a complete answer.

    Args:
        user_id:      Authenticated user's ID.
        question:     The user's natural-language question.
        language:     Response language code ("en", "hi", "gu").
        k:            How many chunks to retrieve (defaults to settings.RETRIEVER_TOP_K).
        document_ids: Restrict context to these document IDs (None = all docs).

    Returns:
        {
            "answer":  str,
            "sources": list[dict],   # citations
            "model":   str,          # Ollama model name
        }
    """
    top_k = k or settings.RETRIEVER_TOP_K

    if document_ids:
        # Custom retrieval restricted to specific documents
        from backend.rag.qa_chain import (
            _format_context, _build_sources,
            RAG_PROMPT, LANGUAGE_MAP,
        )
        from backend.rag.llm import get_llm

        try:
            chunks = await retrieve_chunks(
                user_id=user_id,
                query=question,
                k=top_k,
                document_ids=document_ids,
            )
        except RuntimeError as e:
            return {"answer": str(e), "sources": [], "model": settings.OLLAMA_MODEL}

        if not chunks:
            return {
                "answer": "This information was not found in the uploaded documents.",
                "sources": [],
                "model": settings.OLLAMA_MODEL,
            }

        context = _format_context(chunks)
        lang_label = LANGUAGE_MAP.get(language, "English")
        try:
            llm = get_llm(streaming=False)
            result = await asyncio.get_event_loop().run_in_executor(
                None,
                lambda: llm.invoke(
                    RAG_PROMPT.format(
                        context=context, question=question, language=lang_label
                    )
                ),
            )
            answer = result.content if hasattr(result, "content") else str(result)
        except Exception as e:
            logger.error(f"LLM error in rag_service.ask: {e}")
            answer = (
                f"AI model unavailable. Ensure Ollama is running with "
                f"'{settings.OLLAMA_MODEL}'.\nRun: ollama pull {settings.OLLAMA_MODEL}"
            )

        return {
            "answer": answer.strip(),
            "sources": _build_sources(chunks),
            "model": settings.OLLAMA_MODEL,
        }

    # Default: use qa_chain (which handles embedding + retrieval internally)
    return await answer_question(user_id=user_id, question=question, language=language, k=top_k)


# ── Streaming answer ──────────────────────────────────────────────────────────

async def stream_ask(
    user_id: str,
    question: str,
    language: str = "en",
    k: int | None = None,
) -> AsyncGenerator[str, None]:
    """
    Streaming RAG answer via Server-Sent Events.

    Yields SSE-formatted strings (``data: {...}\\n\\n``).
    Message types:
        - ``sources``  → list of citation objects (sent first)
        - ``token``    → incremental text token from the LLM
        - ``done``     → signals end of stream
        - ``error``    → error message
    """
    top_k = k or settings.RETRIEVER_TOP_K
    async for chunk in stream_answer(
        user_id=user_id,
        question=question,
        language=language,
        k=top_k,
    ):
        yield chunk


# ── Indexing ──────────────────────────────────────────────────────────────────

async def index_document(
    document_id: str,
    user_id: str,
    file_path: str,
    file_type: str,
    doc_name: str,
) -> dict:
    """
    Extract text from *file_path*, chunk it, embed it, and store it in the
    user's FAISS vector store.

    This is a synchronous-style coroutine – call it inside a background task
    (e.g. ``asyncio.create_task``) so it does not block the HTTP response.

    Args:
        document_id: UUID string of the document record in the database.
        user_id:     Owner's UUID string.
        file_path:   Absolute path to the uploaded file on disk.
        file_type:   ``"PDF"``, ``"DOCX"``, or ``"TXT"``.
        doc_name:    Human-readable document name (for citations).

    Returns:
        {
            "document_id": str,
            "chunk_count": int,
            "status":      "indexed" | "error",
            "error":       str | None,
        }
    """
    try:
        # 1. Extract & clean text
        text = extract_text(file_path, file_type)
        text = clean_text(text)

        if not text.strip():
            return {
                "document_id": document_id,
                "chunk_count": 0,
                "status": "error",
                "error": "No extractable text found in document.",
            }

        # 2. Chunk
        metadata = {
            "document_id": document_id,
            "user_id": user_id,
            "document_name": doc_name,
            "file_type": file_type,
        }
        chunks = chunk_text(text, metadata)

        # 3. Embed
        chunk_texts_list = [c["content"] for c in chunks]
        embeddings = await embed_texts(chunk_texts_list)

        # 4. Store in FAISS
        store = get_user_store(user_id)
        store.add_chunks(chunks, embeddings, document_id, doc_name)

        logger.info(
            "rag_service.index_document: document_id=%s chunks=%d",
            document_id,
            len(chunks),
        )
        return {
            "document_id": document_id,
            "chunk_count": len(chunks),
            "status": "indexed",
            "error": None,
        }

    except Exception as e:
        logger.error(
            "rag_service.index_document failed for %s: %s", document_id, e, exc_info=True
        )
        return {
            "document_id": document_id,
            "chunk_count": 0,
            "status": "error",
            "error": str(e)[:500],
        }


# ── Deletion ──────────────────────────────────────────────────────────────────

def delete_document(user_id: str, document_id: str) -> None:
    """
    Remove all vector store chunks belonging to *document_id* from the
    user's FAISS index.  Rebuilds the index in-place.

    Args:
        user_id:     Owner's UUID string.
        document_id: UUID string of the document to remove.
    """
    try:
        store = get_user_store(user_id)
        store.delete_document(document_id)
        logger.info(
            "rag_service.delete_document: removed document_id=%s for user=%s",
            document_id,
            user_id,
        )
    except Exception as e:
        logger.error(
            "rag_service.delete_document failed for %s: %s", document_id, e, exc_info=True
        )
        raise


# ── Stats ─────────────────────────────────────────────────────────────────────

def get_store_stats(user_id: str) -> dict:
    """
    Return lightweight stats about the user's vector store without running a search.

    Returns:
        {
            "total_vectors":   int,
            "total_documents": int,
        }
    """
    return get_retriever_stats(user_id)
