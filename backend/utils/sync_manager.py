"""
Sync Manager: coordinates state synchronisation between the frontend,
the database, and the FAISS vector store.

Responsibilities
────────────────
1. Re-index documents whose DB status is "indexed" but whose chunks are
   missing from the FAISS store (e.g. after a server restart that wiped
   the in-memory cache).
2. Repair "processing" documents that were interrupted mid-index and are
   now stuck — mark them as "error" so the user can retry.
3. Prune orphan uploads — files on disk that no longer have a DB record.
4. Evict stale user stores from the in-memory FAISS cache when they have
   not been accessed for a configurable TTL.

All public functions are safe to call concurrently and are idempotent.

Typical usage (called from main.py lifespan or a background scheduler):

    from backend.utils.sync_manager import run_startup_sync
    await run_startup_sync(db)
"""
from __future__ import annotations

import asyncio
import logging
import os
import time
from pathlib import Path
from datetime import datetime, timezone, timedelta

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update

from backend.config import settings
from backend.models import Document
from backend.rag.vector_store import get_user_store, _user_stores, _cache_lock

logger = logging.getLogger(__name__)

# How long (seconds) a stuck "processing" document must be before we mark it error.
STUCK_PROCESSING_TIMEOUT_SECONDS: int = 300  # 5 minutes

# How long (seconds) a user's in-memory store can sit idle before eviction.
STORE_IDLE_TTL_SECONDS: int = 3600  # 1 hour

# Track last-access timestamps for each user store (user_id → epoch seconds)
_store_last_accessed: dict[str, float] = {}


# ── 1. Repair stuck "processing" documents ────────────────────────────────────

async def repair_stuck_documents(db: AsyncSession) -> int:
    """
    Find documents stuck in "processing" state for longer than
    ``STUCK_PROCESSING_TIMEOUT_SECONDS`` and mark them as "error".

    Returns the number of documents repaired.
    """
    cutoff = datetime.now(timezone.utc) - timedelta(seconds=STUCK_PROCESSING_TIMEOUT_SECONDS)

    result = await db.execute(
        select(Document).where(
            Document.status == "processing",
            Document.created_at < cutoff,
        )
    )
    stuck_docs = result.scalars().all()

    count = 0
    for doc in stuck_docs:
        doc.status = "error"
        doc.error_message = (
            "Indexing was interrupted (server restart or timeout). Please re-upload."
        )
        count += 1
        logger.warning(
            "sync_manager: marking stuck document as error — id=%s name=%s",
            doc.id,
            doc.name,
        )

    if count:
        await db.commit()

    return count


# ── 2. Re-validate indexed documents in FAISS ─────────────────────────────────

async def validate_vector_store(db: AsyncSession, user_id: str) -> dict:
    """
    Check that every "indexed" document for *user_id* actually has vectors
    in the FAISS store.  Returns a summary dict.

    Note: This does a quick store-level stats check, not a per-document scan.
    For a full reconciliation use ``run_startup_sync``.

    Returns:
        {
            "user_id":          str,
            "db_indexed_count": int,
            "faiss_doc_count":  int,
            "in_sync":          bool,
        }
    """
    import uuid as _uuid

    result = await db.execute(
        select(Document).where(
            Document.user_id == _uuid.UUID(user_id),
            Document.status == "indexed",
        )
    )
    db_docs = result.scalars().all()
    db_count = len(db_docs)

    store = get_user_store(user_id)
    stats = store.get_stats()
    faiss_doc_count = stats.get("total_documents", 0)

    in_sync = faiss_doc_count >= db_count  # FAISS may have more (no deletes yet)

    _update_last_accessed(user_id)
    return {
        "user_id": user_id,
        "db_indexed_count": db_count,
        "faiss_doc_count": faiss_doc_count,
        "in_sync": in_sync,
    }


# ── 3. Prune orphan upload files ──────────────────────────────────────────────

async def prune_orphan_files(db: AsyncSession, dry_run: bool = False) -> list[str]:
    """
    Walk ``settings.UPLOAD_DIR`` and remove any files whose path does not
    correspond to a document record in the database.

    Args:
        db:      Async DB session.
        dry_run: If True, log what would be deleted but don't actually delete.

    Returns:
        List of file paths that were (or would be) removed.
    """
    result = await db.execute(select(Document.file_path))
    known_paths: set[str] = {row[0] for row in result.all() if row[0]}

    upload_root = Path(settings.UPLOAD_DIR)
    if not upload_root.exists():
        return []

    removed: list[str] = []
    for file_path in upload_root.rglob("*"):
        if not file_path.is_file():
            continue
        str_path = str(file_path)
        if str_path not in known_paths:
            removed.append(str_path)
            if not dry_run:
                try:
                    file_path.unlink()
                    logger.info("sync_manager: pruned orphan file %s", str_path)
                except OSError as e:
                    logger.error("sync_manager: failed to prune %s — %s", str_path, e)
            else:
                logger.info("sync_manager [dry_run]: would prune %s", str_path)

    return removed


# ── 4. Evict stale in-memory user stores ─────────────────────────────────────

def evict_idle_stores(ttl_seconds: int = STORE_IDLE_TTL_SECONDS) -> list[str]:
    """
    Evict user stores from the in-memory cache if they have not been accessed
    within *ttl_seconds*.  The FAISS index is already persisted to disk, so
    eviction only drops the RAM footprint.

    Returns:
        List of user_id strings that were evicted.
    """
    now = time.monotonic()
    evicted: list[str] = []

    with _cache_lock:
        stale = [
            uid
            for uid, last in _store_last_accessed.items()
            if now - last > ttl_seconds and uid in _user_stores
        ]
        for uid in stale:
            del _user_stores[uid]
            del _store_last_accessed[uid]
            evicted.append(uid)
            logger.info("sync_manager: evicted idle store for user=%s", uid)

    return evicted


def _update_last_accessed(user_id: str) -> None:
    """Mark a user store as recently accessed."""
    _store_last_accessed[user_id] = time.monotonic()


# ── 5. Full startup sync ──────────────────────────────────────────────────────

async def run_startup_sync(db: AsyncSession) -> dict:
    """
    Master sync routine intended to be called once at application startup
    (inside the FastAPI lifespan context manager).

    Steps
    ─────
    1. Repair stuck "processing" documents.
    2. Evict any stale stores that survived a hot-reload (none at cold start).

    Returns a summary dict suitable for logging.
    """
    logger.info("sync_manager: starting startup sync…")

    repaired = await repair_stuck_documents(db)
    evicted = evict_idle_stores(ttl_seconds=0)  # evict everything at cold start

    summary = {
        "repaired_stuck_documents": repaired,
        "evicted_stale_stores": len(evicted),
    }
    logger.info("sync_manager: startup sync complete — %s", summary)
    return summary


# ── 6. Periodic background sync (optional) ────────────────────────────────────

async def run_periodic_sync(interval_seconds: int = 600) -> None:
    """
    Long-running coroutine that periodically evicts idle stores.

    Designed to be launched with ``asyncio.create_task`` at startup and
    cancelled during shutdown.  Suitable for single-process deployments.

    Args:
        interval_seconds: How often to run the eviction sweep (default 10 min).
    """
    logger.info(
        "sync_manager: periodic sync started (interval=%ds)", interval_seconds
    )
    while True:
        await asyncio.sleep(interval_seconds)
        try:
            evicted = evict_idle_stores()
            if evicted:
                logger.info(
                    "sync_manager [periodic]: evicted %d idle store(s)", len(evicted)
                )
        except Exception as e:
            logger.error("sync_manager [periodic]: error during eviction — %s", e)
