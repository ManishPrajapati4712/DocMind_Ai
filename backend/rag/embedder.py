"""
Embedder: wraps Ollama nomic-embed-text embeddings.

Fixes applied:
  - Full [EMBEDDING] stage logging
  - No fallback — raises RuntimeError on failure so pipeline stops cleanly
"""
from __future__ import annotations
import logging
from langchain_ollama import OllamaEmbeddings
from backend.config import settings

logger = logging.getLogger(__name__)

_embedder: OllamaEmbeddings | None = None


def get_embedder() -> OllamaEmbeddings:
    global _embedder
    if _embedder is None:
        logger.info(
            "[EMBEDDING] Initialising OllamaEmbeddings model=%s base_url=%s",
            settings.OLLAMA_EMBED_MODEL, settings.OLLAMA_BASE_URL,
        )
        _embedder = OllamaEmbeddings(
            base_url=settings.OLLAMA_BASE_URL,
            model=settings.OLLAMA_EMBED_MODEL,
        )
    return _embedder


async def embed_texts(texts: list[str]) -> list[list[float]]:
    """Embed a list of texts. Returns list of embedding vectors."""
    logger.info("[EMBEDDING] Embedding %d texts with model=%s", len(texts), settings.OLLAMA_EMBED_MODEL)
    embedder = get_embedder()
    try:
        embeddings = await embedder.aembed_documents(texts)
        logger.info(
            "[EMBEDDING] OK — got %d embeddings, dim=%d",
            len(embeddings), len(embeddings[0]) if embeddings else 0,
        )
        return embeddings
    except Exception as e:
        logger.error("[EMBEDDING] Failed: %s", e, exc_info=True)
        raise RuntimeError(
            f"Embedding service unavailable. Is Ollama running with '{settings.OLLAMA_EMBED_MODEL}'? "
            f"Run: ollama pull {settings.OLLAMA_EMBED_MODEL}"
        ) from e


async def embed_query(text: str) -> list[float]:
    """Embed a single query string."""
    logger.info("[EMBEDDING] Embedding query: %r", text[:80])
    embedder = get_embedder()
    try:
        vec = await embedder.aembed_query(text)
        logger.info("[EMBEDDING] Query embedded dim=%d", len(vec))
        return vec
    except Exception as e:
        logger.error("[EMBEDDING] Query embedding failed: %s", e, exc_info=True)
        raise RuntimeError(
            f"Embedding service unavailable. Is Ollama running? "
            f"Run: ollama pull {settings.OLLAMA_EMBED_MODEL}"
        ) from e
