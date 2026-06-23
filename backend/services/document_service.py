"""
Document service: upload, index, delete, rename, list, search.
"""
from __future__ import annotations
import asyncio
import logging
import os
import uuid
from pathlib import Path

import aiofiles
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func

from backend.config import settings
from backend.models import Document, Analytics
from backend.rag.chunker import chunk_text
from backend.rag.embedder import embed_texts
from backend.rag.vector_store import get_user_store
from backend.utils.text_extraction import extract_text, clean_text
from backend.utils.file_validation import compute_sha256

logger = logging.getLogger(__name__)


async def save_document_file(content: bytes, user_id: str, filename: str) -> str:
    """Save file bytes to disk. Returns storage path."""
    user_dir = Path(settings.UPLOAD_DIR) / user_id
    user_dir.mkdir(parents=True, exist_ok=True)
    file_path = user_dir / filename
    async with aiofiles.open(str(file_path), "wb") as f:
        await f.write(content)
    return str(file_path)


async def index_document_background(
    db: AsyncSession,
    document_id: str,
    user_id: str,
    file_path: str,
    file_type: str,
    doc_name: str,
):
    """
    Background task: extract text → chunk → embed → store in FAISS.
    Updates document status in DB.
    """
    from backend.models.base import AsyncSessionLocal

    async with AsyncSessionLocal() as session:
        try:
            # 1. Extract text
            text = extract_text(file_path, file_type)
            text = clean_text(text)

            if not text.strip():
                await _set_document_status(session, document_id, "error", "No text could be extracted")
                return

            # 2. Chunk
            metadata = {
                "document_id": document_id,
                "user_id": user_id,
                "document_name": doc_name,
                "file_type": file_type,
            }
            chunks = chunk_text(text, metadata)

            # 3. Embed
            chunk_texts = [c["content"] for c in chunks]
            embeddings = await embed_texts(chunk_texts)

            # 4. Store in FAISS
            store = get_user_store(user_id)
            store.add_chunks(chunks, embeddings, document_id, doc_name)

            # 5. Update DB status
            await _set_document_status(
                session, document_id, "indexed",
                chunk_count=len(chunks),
            )

            logger.info(f"Indexed document {document_id}: {len(chunks)} chunks")

        except Exception as e:
            logger.error(f"Indexing failed for {document_id}: {e}", exc_info=True)
            await _set_document_status(session, document_id, "error", str(e)[:500])


async def _set_document_status(
    session: AsyncSession,
    document_id: str,
    status: str,
    error_message: str | None = None,
    chunk_count: int | None = None,
):
    result = await session.execute(
        select(Document).where(Document.id == uuid.UUID(document_id))
    )
    doc = result.scalar_one_or_none()
    if doc:
        doc.status = status
        if error_message:
            doc.error_message = error_message
        if chunk_count is not None:
            doc.chunk_count = chunk_count
        await session.commit()


async def get_user_documents(db: AsyncSession, user_id: str, query: str = "") -> list[dict]:
    """List all documents for a user, with optional search."""
    stmt = select(Document).where(Document.user_id == uuid.UUID(user_id))
    if query:
        stmt = stmt.where(Document.name.ilike(f"%{query}%"))
    stmt = stmt.order_by(Document.created_at.desc())
    result = await db.execute(stmt)
    docs = result.scalars().all()
    return [d.to_dict() for d in docs]


async def get_document_stats(db: AsyncSession, user_id: str) -> dict:
    """Get storage and document count stats for a user."""
    result = await db.execute(
        select(
            func.count(Document.id).label("count"),
            func.sum(Document.size_bytes).label("total_bytes"),
        ).where(Document.user_id == uuid.UUID(user_id))
    )
    row = result.one()
    return {
        "count": row.count or 0,
        "total_bytes": int(row.total_bytes or 0),
    }
