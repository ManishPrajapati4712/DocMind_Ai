"""
Chat routes: sessions, messages, streaming ask, regenerate, export, delete.
"""
import json
import uuid
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from backend.models import get_db, Chat, ChatMessage, User
from backend.auth.dependencies import get_current_user
from backend.rag.qa_chain import stream_answer, answer_question
from backend.services.analytics_service import log_event

router = APIRouter(prefix="/chat", tags=["chat"])


# ── Sessions ──────────────────────────────────────────────────────────────────

@router.get("/sessions")
async def list_sessions(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    result = await db.execute(
        select(Chat).where(Chat.user_id == current_user.id).order_by(Chat.updated_at.desc())
    )
    chats = result.scalars().all()
    return {"sessions": [c.to_dict() for c in chats]}


class CreateSessionRequest(BaseModel):
    title: str = "New chat"


@router.post("/sessions")
async def create_session(
    body: CreateSessionRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    chat = Chat(user_id=current_user.id, title=body.title)
    db.add(chat)
    await db.commit()
    await db.refresh(chat)
    return {"session": chat.to_dict()}


@router.delete("/sessions/{session_id}")
async def delete_session(
    session_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    result = await db.execute(
        select(Chat).where(Chat.id == uuid.UUID(session_id), Chat.user_id == current_user.id)
    )
    chat = result.scalar_one_or_none()
    if not chat:
        raise HTTPException(status_code=404, detail="Session not found")
    await db.delete(chat)
    await db.commit()
    return {"ok": True}


# ── Messages ──────────────────────────────────────────────────────────────────

@router.get("/sessions/{session_id}/messages")
async def get_messages(
    session_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    # Verify ownership
    result = await db.execute(
        select(Chat).where(Chat.id == uuid.UUID(session_id), Chat.user_id == current_user.id)
    )
    if not result.scalar_one_or_none():
        raise HTTPException(status_code=404, detail="Session not found")

    msgs = await db.execute(
        select(ChatMessage)
        .where(ChatMessage.chat_id == uuid.UUID(session_id))
        .order_by(ChatMessage.created_at)
    )
    return {"messages": [m.to_dict() for m in msgs.scalars().all()]}


# ── Streaming Ask ─────────────────────────────────────────────────────────────

class AskRequest(BaseModel):
    question: str
    language: str = "en"


@router.post("/sessions/{session_id}/ask")
async def ask_question_stream(
    session_id: str,
    body: AskRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    # Verify ownership
    result = await db.execute(
        select(Chat).where(Chat.id == uuid.UUID(session_id), Chat.user_id == current_user.id)
    )
    chat = result.scalar_one_or_none()
    if not chat:
        raise HTTPException(status_code=404, detail="Session not found")

    # Save user message
    user_msg = ChatMessage(
        chat_id=uuid.UUID(session_id),
        role="user",
        content=body.question,
    )
    db.add(user_msg)

    # Auto-update chat title from first question
    if chat.title == "New chat":
        chat.title = body.question[:60] + ("..." if len(body.question) > 60 else "")

    await db.commit()

    # Log analytics
    await log_event(db, str(current_user.id), "question", {
        "session_id": session_id,
        "question_length": len(body.question),
    })

    async def event_stream():
        collected_answer = []
        collected_sources = []

        async for chunk in stream_answer(
            user_id=str(current_user.id),
            question=body.question,
            language=body.language,
        ):
            yield chunk
            # Parse to collect for DB storage
            try:
                data_str = chunk.replace("data: ", "").strip()
                if data_str:
                    data = json.loads(data_str)
                    if data.get("type") == "token":
                        collected_answer.append(data.get("content", ""))
                    elif data.get("type") == "sources":
                        collected_sources = data.get("content", [])
            except Exception:
                pass

        # Save assistant message to DB
        from backend.models.base import AsyncSessionLocal
        async with AsyncSessionLocal() as save_session:
            assistant_msg = ChatMessage(
                chat_id=uuid.UUID(session_id),
                role="assistant",
                content="".join(collected_answer),
                sources=json.dumps(collected_sources) if collected_sources else None,
            )
            save_session.add(assistant_msg)
            await save_session.commit()

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        },
    )


@router.post("/sessions/{session_id}/regenerate")
async def regenerate_last(
    session_id: str,
    body: AskRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Regenerate the last assistant response."""
    # Same as ask but delete last assistant message first
    result = await db.execute(
        select(ChatMessage)
        .where(ChatMessage.chat_id == uuid.UUID(session_id), ChatMessage.role == "assistant")
        .order_by(ChatMessage.created_at.desc())
        .limit(1)
    )
    last = result.scalar_one_or_none()
    if last:
        await db.delete(last)
        await db.commit()

    return await ask_question_stream(session_id, body, db, current_user)


@router.get("/sessions/{session_id}/export")
async def export_chat(
    session_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    result = await db.execute(
        select(Chat).where(Chat.id == uuid.UUID(session_id), Chat.user_id == current_user.id)
    )
    chat = result.scalar_one_or_none()
    if not chat:
        raise HTTPException(status_code=404, detail="Session not found")

    msgs_result = await db.execute(
        select(ChatMessage)
        .where(ChatMessage.chat_id == uuid.UUID(session_id))
        .order_by(ChatMessage.created_at)
    )
    messages = [m.to_dict() for m in msgs_result.scalars().all()]

    # Format as markdown
    lines = [f"# Chat Export: {chat.title}", f"Exported: {__import__('datetime').datetime.utcnow().isoformat()}", ""]
    for msg in messages:
        role = "**You**" if msg["role"] == "user" else "**DocMind AI**"
        lines.append(f"{role}: {msg['content']}")
        if msg.get("sources"):
            lines.append("\n*Sources:*")
            for s in msg["sources"]:
                lines.append(f"- {s.get('document_name')}, Para {s.get('paragraph', '?')}")
        lines.append("")

    content = "\n".join(lines)
    return {"content": content, "filename": f"chat_{session_id[:8]}.md"}


@router.get("/suggestions")
async def get_suggestions(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Return context-aware suggested questions based on uploaded docs."""
    from backend.models import Document
    result = await db.execute(
        select(Document.name)
        .where(Document.user_id == current_user.id, Document.status == "indexed")
        .limit(3)
    )
    doc_names = [row[0] for row in result.all()]

    if not doc_names:
        suggestions = [
            "Upload a document to get started",
            "What types of files can I upload?",
            "How does DocMind AI work?",
        ]
    else:
        suggestions = [
            f"Summarize '{doc_names[0]}'",
            f"What are the key points in {doc_names[0]}?",
            "Compare the documents I've uploaded",
            "Find all action items across my documents",
        ]

    return {"suggestions": suggestions}
