"""
Text chunker: splits extracted document text into overlapping chunks.

Fixes applied:
  - Full [CHUNKING] logging with chunk count and size stats
"""
import logging
import re
from langchain_text_splitters import RecursiveCharacterTextSplitter
from backend.config import settings

logger = logging.getLogger(__name__)


def create_chunker() -> RecursiveCharacterTextSplitter:
    return RecursiveCharacterTextSplitter(
        chunk_size=settings.CHUNK_SIZE,
        chunk_overlap=settings.CHUNK_OVERLAP,
        length_function=len,
        separators=["\n\n", "\n", ". ", "! ", "? ", " ", ""],
    )


def chunk_text(text: str, metadata: dict | None = None) -> list[dict]:
    """
    Splits text into chunks. Returns list of dicts with 'content' and 'metadata'.
    """
    logger.info(
        "[CHUNKING] Starting chunking — text_length=%d chunk_size=%d overlap=%d",
        len(text), settings.CHUNK_SIZE, settings.CHUNK_OVERLAP,
    )

    chunker = create_chunker()
    chunks = chunker.split_text(text)

    logger.info("[CHUNKING] Produced %d chunks from text", len(chunks))

    result = []
    for i, chunk in enumerate(chunks):
        chunk_meta = {
            "chunk_index": i,
            "chunk_total": len(chunks),
        }
        if metadata:
            chunk_meta.update(metadata)

        # Extract paragraph number from chunk if present
        para_match = re.search(r'\[Paragraph (\d+)\]', chunk)
        page_match = re.search(r'\[Page (\d+)\]', chunk)
        if para_match:
            chunk_meta["paragraph"] = int(para_match.group(1))
        if page_match:
            chunk_meta["page"] = int(page_match.group(1))

        result.append({"content": chunk, "metadata": chunk_meta})
        logger.debug(
            "[CHUNKING] chunk[%d] len=%d para=%s page=%s",
            i, len(chunk), chunk_meta.get("paragraph"), chunk_meta.get("page"),
        )

    return result
