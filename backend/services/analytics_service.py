"""
Analytics service: event logging and aggregation queries.
"""
from __future__ import annotations
import uuid
from datetime import datetime, timedelta, timezone
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, text
from backend.models import Analytics, Document, Chat, ChatMessage


async def log_event(
    db: AsyncSession,
    user_id: str,
    event_type: str,
    payload: dict | None = None,
):
    """Log an analytics event."""
    event = Analytics(
        user_id=uuid.UUID(user_id),
        event_type=event_type,
        event_payload=payload or {},
    )
    db.add(event)
    await db.commit()


async def get_dashboard_stats(db: AsyncSession, user_id: str) -> dict:
    uid = uuid.UUID(user_id)

    # Documents
    doc_result = await db.execute(
        select(func.count(Document.id), func.sum(Document.size_bytes))
        .where(Document.user_id == uid)
    )
    doc_row = doc_result.one()
    total_docs = doc_row[0] or 0
    total_bytes = int(doc_row[1] or 0)

    # Chats
    chat_result = await db.execute(
        select(func.count(Chat.id)).where(Chat.user_id == uid)
    )
    total_chats = chat_result.scalar() or 0

    # Questions (user messages in chat history)
    q_result = await db.execute(
        select(func.count(ChatMessage.id))
        .join(Chat, ChatMessage.chat_id == Chat.id)
        .where(Chat.user_id == uid, ChatMessage.role == "user")
    )
    total_questions = q_result.scalar() or 0

    return {
        "totalDocuments": total_docs,
        "totalChats": total_chats,
        "questionsAsked": total_questions,
        "storageUsedMb": round(total_bytes / (1024 * 1024), 1),
        "storageLimitMb": 2048,
    }


async def get_upload_trend(db: AsyncSession, user_id: str, days: int = 7) -> list[dict]:
    uid = uuid.UUID(user_id)
    cutoff = datetime.now(timezone.utc) - timedelta(days=days)

    result = await db.execute(
        select(
            func.date(Document.created_at).label("day"),
            func.count(Document.id).label("uploads"),
        )
        .where(Document.user_id == uid, Document.created_at >= cutoff)
        .group_by(func.date(Document.created_at))
        .order_by(func.date(Document.created_at))
    )
    rows = result.all()

    # Fill gaps with 0
    trend = []
    today = datetime.now(timezone.utc).date()
    day_map = {row.day: row.uploads for row in rows}
    for i in range(days - 1, -1, -1):
        d = today - timedelta(days=i)
        trend.append({
            "day": d.strftime("%a"),
            "date": d.isoformat(),
            "uploads": day_map.get(d, 0),
        })
    return trend


async def get_activity_trend(db: AsyncSession, user_id: str, weeks: int = 4) -> list[dict]:
    uid = uuid.UUID(user_id)
    cutoff = datetime.now(timezone.utc) - timedelta(weeks=weeks)

    chat_result = await db.execute(
        select(
            func.date_trunc("week", Chat.created_at).label("week"),
            func.count(Chat.id).label("chats"),
        )
        .where(Chat.user_id == uid, Chat.created_at >= cutoff)
        .group_by(text("week"))
        .order_by(text("week"))
    )

    q_result = await db.execute(
        select(
            func.date_trunc("week", ChatMessage.created_at).label("week"),
            func.count(ChatMessage.id).label("questions"),
        )
        .join(Chat, ChatMessage.chat_id == Chat.id)
        .where(Chat.user_id == uid, ChatMessage.role == "user", ChatMessage.created_at >= cutoff)
        .group_by(text("week"))
        .order_by(text("week"))
    )

    chat_map = {row.week: row.chats for row in chat_result.all()}
    q_map = {row.week: row.questions for row in q_result.all()}
    all_weeks = sorted(set(list(chat_map.keys()) + list(q_map.keys())))

    return [
        {
            "week": f"W{i+1}",
            "chats": chat_map.get(w, 0),
            "questions": q_map.get(w, 0),
        }
        for i, w in enumerate(all_weeks)
    ] or [{"week": "W1", "chats": 0, "questions": 0}]


async def get_language_distribution(db: AsyncSession, user_id: str) -> list[dict]:
    uid = uuid.UUID(user_id)
    result = await db.execute(
        select(Document.language, func.count(Document.id).label("value"))
        .where(Document.user_id == uid)
        .group_by(Document.language)
    )
    lang_map = {"en": "English", "hi": "Hindi", "gu": "Gujarati"}
    return [
        {"name": lang_map.get(row.language, row.language), "value": row.value}
        for row in result.all()
    ] or [{"name": "English", "value": 0}]


async def get_recent_activity(db: AsyncSession, user_id: str, limit: int = 10) -> list[dict]:
    uid = uuid.UUID(user_id)
    result = await db.execute(
        select(Analytics)
        .where(Analytics.user_id == uid)
        .order_by(Analytics.created_at.desc())
        .limit(limit)
    )
    events = result.scalars().all()
    return [e.to_dict() for e in events]
