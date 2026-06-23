"""
QA Chain: RAG pipeline — retrieve context → call qwen3:8b → return answer.

ROOT CAUSES FIXED (2026-06-23):
  1. stream_answer() sent sources BEFORE the empty-chunks guard — sources appeared
     in UI even when NOT_FOUND was about to be returned.  Guard now comes first.
  2. qwen3:8b with temperature=0.0 sometimes emits ALL content inside <think> tags
     and leaves the post-think `response` field empty.  Fix: raise temperature to
     0.1 so the model emits a visible answer after thinking.
  3. When sent_any=False after stripping <think> blocks the fallback was incorrectly
     returning NOT_FOUND even though chunks existed.  Fix: non-streaming path is used
     as a fallback if streaming yields nothing, and we NEVER return NOT_FOUND when
     chunks are present.
  4. Prompt updated: explicit instruction that NOT_FOUND is only allowed when context
     is completely empty; comparison/analysis questions must be answered using context.
  5. score_threshold=0.0 in retriever so no chunks are discarded by score.
  6. Full pipeline logging: [QUESTION] [QUERY_EMBEDDING] [RETRIEVED_CHUNKS]
     [CONTEXT_SENT_TO_LLM] [FINAL_PROMPT] [RAW_LLM_OUTPUT] [FINAL_RESPONSE]

Logging stages emitted:
  QUESTION / RETRIEVED_CHUNKS / CONTEXT_SENT_TO_LLM / FINAL_PROMPT /
  RAW_LLM_OUTPUT / FINAL_RESPONSE
"""
from __future__ import annotations
import json
import logging
import re
from datetime import datetime
from typing import AsyncGenerator

from langchain_core.prompts import PromptTemplate

from backend.rag.embedder import embed_query
from backend.rag.vector_store import get_user_store
from backend.config import settings

logger = logging.getLogger(__name__)

# ── Prompt ────────────────────────────────────────────────────────────────────
# Key design decisions:
#  • "ONLY from the context" — prevents outside-knowledge hallucination
#  • "analyse, compare, summarise" — allows reasoning WITHIN context data
#  • NOT_FOUND only when context has ZERO relevant info
#  • Explicit citation requirement: document name + paragraph
RAG_PROMPT = PromptTemplate(
    input_variables=["context", "question", "language"],
    template="""You are DocMind AI, an intelligent document assistant.

YOUR RULES:
1. Answer using ONLY the information from the context below.
2. If the context contains retrieved chunks, you MUST provide an answer. NEVER say "This information was not found in the uploaded documents." when context chunks exist.
3. For comparison, analysis or estimation questions: examine every item mentioned in the context, compare them based on available information, and state your conclusion clearly.
4. You MAY use logical reasoning to compare or analyse facts that ARE explicitly stated in the context.
5. When making an estimate or inference, clearly state: "This is an estimate based on the uploaded information."
6. Only respond with EXACTLY "This information was not found in the uploaded documents." if the context is completely empty (no chunks at all).
7. Always cite the source (document name + paragraph number) for every fact you use.
8. Respond in {language}.
9. Never invent facts, names, or figures that are not in the context.

Context from uploaded documents:
{context}

Question: {question}

Answer (use the context above — cite sources — NEVER refuse if context exists):"""
)

LANGUAGE_MAP = {
    "en": "English",
    "hi": "Hindi (हिन्दी)",
    "gu": "Gujarati (ગુજરાતી)",
}

NOT_FOUND_MSG = "This information was not found in the uploaded documents."

# Temperature for Ollama calls — must be > 0 so qwen3 emits visible text
# after its <think> block instead of leaving the response field empty.
_OLLAMA_TEMPERATURE = 0.1


# ── Think-tag stripping ───────────────────────────────────────────────────────

def _strip_think_tags(text: str) -> str:
    """
    Remove <think>…</think> blocks emitted by qwen3 thinking mode.
    Handles complete blocks and unclosed opening tags.
    """
    # Remove complete blocks (non-greedy, across newlines)
    text = re.sub(r"<think>.*?</think>", "", text, flags=re.DOTALL)
    # Remove any unclosed <think> and everything after it
    text = re.sub(r"<think>.*", "", text, flags=re.DOTALL)
    return text.strip()


# ── Context / source builders ─────────────────────────────────────────────────

def _format_context(chunks: list[dict]) -> str:
    """Format retrieved chunks (sorted by score desc) into a context string."""
    parts = []
    for i, chunk in enumerate(chunks):
        doc_name = chunk.get("document_name", "Unknown")
        para     = chunk.get("paragraph")
        page     = chunk.get("page")
        location = (
            f"Para {para}" if para else
            f"Page {page}" if page else
            f"Chunk {i + 1}"
        )
        parts.append(f"[Source: {doc_name} | {location}]\n{chunk['content']}")
    return "\n\n---\n\n".join(parts)


def _build_sources(chunks: list[dict]) -> list[dict]:
    """Build citation objects for the frontend."""
    sources = []
    seen: set = set()
    for chunk in chunks:
        key = (chunk.get("document_id"), chunk.get("chunk_index"))
        if key in seen:
            continue
        seen.add(key)
        content = chunk["content"]
        sources.append({
            "document_id":   chunk.get("document_id"),
            "document_name": chunk.get("document_name"),
            "paragraph":     chunk.get("paragraph"),
            "page":          chunk.get("page"),
            "excerpt":       content[:300] + "..." if len(content) > 300 else content,
            "score":         round(chunk.get("score", 0), 3),
            "timestamp":     datetime.utcnow().isoformat(),
        })
    return sources


# ── Ollama call (non-streaming) ───────────────────────────────────────────────

async def _call_ollama(prompt_text: str) -> str:
    """
    POST to Ollama /api/generate.
    - DO NOT add "think": false — causes empty response field in qwen3
    - Use temperature=0.1 (not 0.0) so qwen3 emits visible text after <think>
    - Strip <think>...</think> from the returned text before returning
    """
    import httpx
    async with httpx.AsyncClient(timeout=180.0) as client:
        resp = await client.post(
            f"{settings.OLLAMA_BASE_URL}/api/generate",
            json={
                "model":   settings.OLLAMA_MODEL,
                "prompt":  prompt_text,
                "stream":  False,
                # DO NOT add "think": false — causes empty response field in qwen3
                "options": {
                    "temperature": _OLLAMA_TEMPERATURE,
                    "num_predict": 1024,
                },
            },
        )
        resp.raise_for_status()
        data = resp.json()
        raw = data.get("response", "")
        logger.info("[RAW_LLM_OUTPUT] length=%d\n%r", len(raw), raw[:600])
        return raw


# ── Non-streaming answer ──────────────────────────────────────────────────────

async def answer_question(
    user_id: str,
    question: str,
    language: str = "en",
    k: int = 5,
) -> dict:
    """Non-streaming RAG answer. Returns {answer, sources, model}."""

    logger.info("[QUESTION] user=%s  question=%r", user_id, question)

    # ── RETRIEVAL ─────────────────────────────────────────────────────────────
    logger.info("[RETRIEVAL] user=%s  question=%r  k=%d", user_id, question, k)
    try:
        query_vec = await embed_query(question)
        logger.info("[QUERY_EMBEDDING] dim=%d", len(query_vec))
    except RuntimeError as e:
        logger.error("[RETRIEVAL] Embed failed: %s", e)
        return {"answer": str(e), "sources": [], "model": settings.OLLAMA_MODEL}

    store      = get_user_store(user_id)
    raw_chunks = store.search(query_vec, k=k)
    # Sort highest relevance first
    chunks     = sorted(raw_chunks, key=lambda c: c.get("score", 0), reverse=True)

    logger.info(
        "[RETRIEVED_CHUNKS] count=%d  (index has %d vectors)",
        len(chunks), store.index.ntotal if store.index else 0,
    )
    for i, c in enumerate(chunks):
        logger.info(
            "[RETRIEVED_CHUNKS]   [%d] score=%.4f  doc=%s  para=%s  | %r",
            i, c.get("score", 0), c.get("document_name"), c.get("paragraph"), c["content"][:120],
        )

    # Only return NOT_FOUND when there are truly no chunks at all
    if not chunks:
        logger.warning("[RETRIEVED_CHUNKS] EMPTY — returning NOT_FOUND without LLM call")
        return {"answer": NOT_FOUND_MSG, "sources": [], "model": settings.OLLAMA_MODEL}

    # ── CONTEXT ───────────────────────────────────────────────────────────────
    context    = _format_context(chunks)
    lang_label = LANGUAGE_MAP.get(language, "English")
    logger.info("[CONTEXT_SENT_TO_LLM] length=%d chars\n%s", len(context), context[:800])

    # ── PROMPT ────────────────────────────────────────────────────────────────
    prompt_text = RAG_PROMPT.format(
        context=context, question=question, language=lang_label
    )
    logger.info(
        "[FINAL_PROMPT] model=%s  length=%d\n%s",
        settings.OLLAMA_MODEL, len(prompt_text), prompt_text[:600],
    )

    # ── LLM CALL ──────────────────────────────────────────────────────────────
    try:
        raw_answer = await _call_ollama(prompt_text)
    except Exception as e:
        logger.error("[RAW_LLM_OUTPUT] Error: %s", e)
        return {
            "answer":  f"AI model error: {e}",
            "sources": _build_sources(chunks),
            "model":   settings.OLLAMA_MODEL,
        }

    # ── STRIP THINK TAGS ──────────────────────────────────────────────────────
    answer = _strip_think_tags(raw_answer)

    # CRITICAL FIX: If after stripping we get empty string AND chunks exist,
    # we must NOT return NOT_FOUND. Instead return the raw output (unstripped)
    # or a safe fallback that uses the context.
    if not answer:
        logger.warning(
            "[FINAL_RESPONSE] Empty after stripping think tags — "
            "chunks exist so NOT returning NOT_FOUND. Using raw output or context summary."
        )
        # Try raw answer without stripping as a last resort
        if raw_answer.strip():
            answer = raw_answer.strip()
        else:
            # Build a minimal answer from context so the user sees something useful
            answer = _build_fallback_answer_from_chunks(chunks, question)

    logger.info("[FINAL_RESPONSE] %r", answer[:300])

    return {
        "answer":  answer,
        "sources": _build_sources(chunks),
        "model":   settings.OLLAMA_MODEL,
    }


def _build_fallback_answer_from_chunks(chunks: list[dict], question: str) -> str:
    """
    Last-resort fallback when the LLM returned empty after think-tag stripping.
    Builds a structured answer directly from the retrieved chunks.
    This ensures the user always sees something useful when chunks exist.
    """
    lines = [
        "Based on the uploaded documents, I found the following relevant information:\n"
    ]
    for i, chunk in enumerate(chunks[:5], 1):
        doc  = chunk.get("document_name", "Unknown")
        para = chunk.get("paragraph")
        loc  = f"Para {para}" if para else f"Chunk {i}"
        content = chunk.get("content", "")[:400]
        lines.append(f"**[{doc} | {loc}]**\n{content}\n")
    lines.append(
        "\n*(Note: The above is extracted directly from your uploaded documents. "
        "Please ask a more specific question for a detailed AI-generated answer.)*"
    )
    return "\n".join(lines)


# ── Streaming answer ──────────────────────────────────────────────────────────

async def stream_answer(
    user_id: str,
    question: str,
    language: str = "en",
    k: int = 5,
) -> AsyncGenerator[str, None]:
    """Streaming RAG answer via SSE. Yields SSE-formatted strings."""

    logger.info("[QUESTION] stream  user=%s  question=%r", user_id, question)

    # ── RETRIEVAL ─────────────────────────────────────────────────────────────
    logger.info("[RETRIEVAL] stream  user=%s  question=%r", user_id, question)
    try:
        query_vec = await embed_query(question)
        logger.info("[QUERY_EMBEDDING] dim=%d", len(query_vec))
    except RuntimeError as e:
        logger.error("[RETRIEVAL] Embed failed: %s", e)
        yield f"data: {json.dumps({'type': 'error', 'content': str(e)})}\n\n"
        return

    store      = get_user_store(user_id)
    raw_chunks = store.search(query_vec, k=k)
    chunks     = sorted(raw_chunks, key=lambda c: c.get("score", 0), reverse=True)

    logger.info("[RETRIEVED_CHUNKS] count=%d for streaming", len(chunks))
    for i, c in enumerate(chunks):
        logger.info(
            "[RETRIEVED_CHUNKS]   [%d] score=%.4f  doc=%s  para=%s  | %r",
            i, c.get("score", 0), c.get("document_name"), c.get("paragraph"), c["content"][:120],
        )

    # CRITICAL FIX: Check empty chunks BEFORE sending sources.
    # Previously sources were sent first then NOT_FOUND was emitted —
    # this caused the UI to show sources + "not found" simultaneously.
    if not chunks:
        logger.warning("[RETRIEVED_CHUNKS] EMPTY — streaming NOT_FOUND")
        yield f"data: {json.dumps({'type': 'sources', 'content': []})}\n\n"
        yield f"data: {json.dumps({'type': 'token',   'content': NOT_FOUND_MSG})}\n\n"
        yield f"data: {json.dumps({'type': 'done',    'content': ''})}\n\n"
        return

    # Send sources AFTER confirming chunks exist
    sources = _build_sources(chunks)
    yield f"data: {json.dumps({'type': 'sources', 'content': sources})}\n\n"

    # ── CONTEXT + PROMPT ──────────────────────────────────────────────────────
    context     = _format_context(chunks)
    lang_label  = LANGUAGE_MAP.get(language, "English")
    prompt_text = RAG_PROMPT.format(
        context=context, question=question, language=lang_label
    )
    logger.info(
        "[CONTEXT_SENT_TO_LLM] length=%d chars\n%s",
        len(context), context[:600],
    )
    logger.info(
        "[FINAL_PROMPT] model=%s  length=%d\n%s",
        settings.OLLAMA_MODEL, len(prompt_text), prompt_text[:500],
    )

    # ── STREAM TOKENS — strip think blocks on the fly ─────────────────────────
    raw_log_buffer = ""  # for [RAW_LLM_OUTPUT] logging
    try:
        import httpx
        think_buffer = ""
        sent_any     = False

        async with httpx.AsyncClient(timeout=180.0) as client:
            async with client.stream(
                "POST",
                f"{settings.OLLAMA_BASE_URL}/api/generate",
                json={
                    "model":   settings.OLLAMA_MODEL,
                    "prompt":  prompt_text,
                    "stream":  True,
                    # DO NOT add "think": false — causes empty response field in qwen3
                    "options": {
                        "temperature": _OLLAMA_TEMPERATURE,
                        "num_predict": 1024,
                    },
                },
            ) as resp:
                async for line in resp.aiter_lines():
                    if not line:
                        continue
                    try:
                        data  = json.loads(line)
                        token = data.get("response", "")

                        if token:
                            raw_log_buffer += token
                            think_buffer   += token
                            clean          = _flush_stream_buffer(think_buffer)
                            think_buffer   = clean["remainder"]
                            if clean["output"]:
                                yield f"data: {json.dumps({'type': 'token', 'content': clean['output']})}\n\n"
                                sent_any = True

                        if data.get("done"):
                            # Flush any remaining buffer
                            if think_buffer:
                                final = _strip_think_tags(think_buffer)
                                if final:
                                    yield f"data: {json.dumps({'type': 'token', 'content': final})}\n\n"
                                    sent_any = True
                            break
                    except json.JSONDecodeError:
                        continue

        logger.info("[RAW_LLM_OUTPUT] length=%d\n%r", len(raw_log_buffer), raw_log_buffer[:600])

        # CRITICAL FIX: If nothing was sent (all content was inside <think> tags)
        # do NOT return NOT_FOUND when chunks exist. Fall back to non-streaming call
        # or build answer from chunks.
        if not sent_any:
            logger.warning(
                "[RAW_LLM_OUTPUT] Nothing emitted after stripping — "
                "chunks exist so falling back to non-streaming call"
            )
            try:
                # Try a fresh non-streaming call as the definitive fallback
                raw_fallback = await _call_ollama(prompt_text)
                fallback_answer = _strip_think_tags(raw_fallback)
                if not fallback_answer:
                    fallback_answer = _build_fallback_answer_from_chunks(chunks, question)
                logger.info("[FINAL_RESPONSE] fallback answer: %r", fallback_answer[:200])
                yield f"data: {json.dumps({'type': 'token', 'content': fallback_answer})}\n\n"
            except Exception as fe:
                logger.error("[FINAL_RESPONSE] Fallback call also failed: %s", fe)
                chunk_answer = _build_fallback_answer_from_chunks(chunks, question)
                yield f"data: {json.dumps({'type': 'token', 'content': chunk_answer})}\n\n"
        else:
            logger.info("[FINAL_RESPONSE] stream complete  sent_any=True")

    except Exception as e:
        logger.error("[RAW_LLM_OUTPUT] Stream error: %s", e)
        yield f"data: {json.dumps({'type': 'error', 'content': str(e)})}\n\n"

    yield f"data: {json.dumps({'type': 'done', 'content': ''})}\n\n"


# ── Stream buffer helper ──────────────────────────────────────────────────────

def _flush_stream_buffer(buffer: str) -> dict:
    """
    Process a streaming token buffer, extracting safe output and
    holding back any in-progress <think> block.

    Returns {"output": str, "remainder": str}
    """
    output    = ""
    remainder = buffer

    while remainder:
        open_pos  = remainder.find("<think>")
        close_pos = remainder.find("</think>")

        if open_pos == -1:
            # No think tag in buffer — all safe
            output   += remainder
            remainder = ""
            break

        # Emit everything before <think>
        output   += remainder[:open_pos]
        remainder = remainder[open_pos:]

        if close_pos == -1:
            # <think> opened but not yet closed — hold entire tail
            break

        # Skip the complete <think>…</think> block
        skip_end  = close_pos + len("</think>")
        remainder = remainder[skip_end:]

    return {"output": output, "remainder": remainder}
