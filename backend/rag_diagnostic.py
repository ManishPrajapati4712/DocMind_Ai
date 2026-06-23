"""
RAG Pipeline Diagnostic - tests every stage.
"""
import asyncio
import sys
import os

sys.stdout.reconfigure(encoding='utf-8')
os.environ.setdefault('PYTHONPATH', 'd:/DocMind AI Pro')

USER_ID = '10949dd8-b7b9-4b5a-af9c-34dde747b931'
QUESTION = 'What is my name?'


async def run_diagnostic():
    print("=" * 60)
    print("RAG PIPELINE DIAGNOSTIC")
    print("=" * 60)

    # ── FAISS_LOAD ────────────────────────────────────────────────
    print("\n[FAISS_LOAD] Loading user store...")
    from backend.rag.vector_store import get_user_store
    store = get_user_store(USER_ID)
    ntotal = store.index.ntotal if store.index else 0
    ndim = store.index.d if store.index else 0
    print(f"[FAISS_LOAD] ntotal={ntotal}, dim={ndim}, metadata_count={len(store.metadata)}")

    if ntotal == 0:
        print("[FAISS_LOAD] ERROR: No vectors in index!")
        return

    # ── EMBEDDING ─────────────────────────────────────────────────
    print(f"\n[EMBEDDING] Embedding query: {QUESTION!r}")
    from backend.rag.embedder import embed_query
    try:
        q_vec = await embed_query(QUESTION)
        print(f"[EMBEDDING] OK dim={len(q_vec)}, sample={q_vec[:3]}")
    except Exception as e:
        print(f"[EMBEDDING] ERROR: {e}")
        return

    # ── RETRIEVAL ─────────────────────────────────────────────────
    print("\n[RETRIEVAL] Searching FAISS index (k=5)...")
    chunks = store.search(q_vec, k=5)
    print(f"[RETRIEVAL] Got {len(chunks)} chunks")
    for i, c in enumerate(chunks):
        score = c.get('score', 0)
        preview = c['content'][:100].replace('\n', ' ')
        print(f"  chunk[{i}] score={score:.4f} | {preview!r}")

    if not chunks:
        print("[RETRIEVAL] ERROR: No chunks returned!")
        return

    # ── CONTEXT ───────────────────────────────────────────────────
    print("\n[CONTEXT] Building context string...")
    from backend.rag.qa_chain import _format_context, RAG_PROMPT, LANGUAGE_MAP
    ctx = _format_context(chunks)
    print(f"[CONTEXT] length={len(ctx)}")
    print(f"[CONTEXT] preview:\n{ctx[:500]}")

    # ── LLM ───────────────────────────────────────────────────────
    print(f"\n[LLM] Sending to {os.environ.get('OLLAMA_MODEL', 'qwen3:8b')}...")
    lang_label = LANGUAGE_MAP.get('en', 'English')
    prompt_text = RAG_PROMPT.format(context=ctx, question=QUESTION, language=lang_label)
    print(f"[LLM] Prompt length={len(prompt_text)}")

    import httpx
    from backend.config import settings
    try:
        async with httpx.AsyncClient(timeout=120.0) as client:
            resp = await client.post(
                f"{settings.OLLAMA_BASE_URL}/api/generate",
                json={
                    "model": settings.OLLAMA_MODEL,
                    "prompt": prompt_text,
                    "stream": False,
                    "options": {"temperature": 0.0, "num_predict": 512},
                },
            )
            result = resp.json()
            answer = result.get('response', '').strip()
            print(f"[LLM] Response: {answer!r}")
    except Exception as e:
        print(f"[LLM] ERROR: {e}")
        return

    # ── ANSWER ────────────────────────────────────────────────────
    print(f"\n[ANSWER] Final answer: {answer!r}")
    print("=" * 60)


asyncio.run(run_diagnostic())
