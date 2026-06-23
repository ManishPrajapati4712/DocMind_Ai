"""
Raw Ollama diagnostic - shows exactly what the API returns
for the RAG context we have, with full logging of every stage.
"""
import asyncio, sys, os, json, re
sys.stdout.reconfigure(encoding='utf-8')

USER_ID = "10949dd8-b7b9-4b5a-af9c-34dde747b931"

QUESTIONS = [
    "What is my name?",
    "What is my favorite sport?",
    "Who is my favorite player?",
    "Compare my projects and tell me which one is the most complex.",
]

async def main():
    # ── FAISS_LOAD ────────────────────────────────────────────────
    from backend.rag.vector_store import get_user_store
    store = get_user_store(USER_ID)
    ntotal = store.index.ntotal if store.index else 0
    print(f"\n[FAISS_LOAD] vectors={ntotal}  metadata={len(store.metadata)}")
    if ntotal == 0:
        print("ERROR: empty index"); return

    # ── EMBEDDING + RETRIEVAL ─────────────────────────────────────
    from backend.rag.embedder import embed_query

    for question in QUESTIONS:
        print("\n" + "="*70)
        print(f"QUESTION: {question}")
        print("="*70)

        q_vec = await embed_query(question)
        raw_chunks = store.search(q_vec, k=5)
        chunks = sorted(raw_chunks, key=lambda c: c.get("score",0), reverse=True)

        print(f"\n[RETRIEVED_CHUNKS] count={len(chunks)}")
        for i, c in enumerate(chunks):
            print(f"  [{i}] score={c.get('score',0):.4f} para={c.get('paragraph')} | {c['content'][:100]!r}")

        # ── CONTEXT ───────────────────────────────────────────────
        parts = []
        for i, c in enumerate(chunks):
            para = c.get("paragraph"); page = c.get("page")
            loc = f"Para {para}" if para else (f"Page {page}" if page else f"Chunk {i+1}")
            parts.append(f"[Source: {c.get('document_name','?')} | {loc}]\n{c['content']}")
        context = "\n\n---\n\n".join(parts)

        print(f"\n[CONTEXT_SENT_TO_LLM] length={len(context)}")
        print(context[:600])

        # ── PROMPT ────────────────────────────────────────────────
        prompt = f"""You are DocMind AI. Answer the question using ONLY the context below.
If the context contains relevant information, you MUST use it to answer — even for comparisons or analysis.
Only say "This information was not found in the uploaded documents." if the context has NO relevant information at all.
Do NOT add outside knowledge. Cite the source.

Context:
{context}

Question: {question}

Answer:"""
        print(f"\n[FINAL_PROMPT] length={len(prompt)}")

        # ── LLM CALL ──────────────────────────────────────────────
        import httpx
        async with httpx.AsyncClient(timeout=120.0) as client:
            resp = await client.post(
                "http://localhost:11434/api/generate",
                json={"model":"qwen3:8b","prompt":prompt,"stream":False,
                      "options":{"temperature":0.0,"num_predict":1024}},
            )
            data = resp.json()
            raw = data.get("response","")

        print(f"\n[RAW_LLM_OUTPUT] length={len(raw)}")
        print(repr(raw[:500]))

        # ── STRIP THINK TAGS ──────────────────────────────────────
        clean = re.sub(r'<think>.*?</think>', '', raw, flags=re.DOTALL)
        clean = re.sub(r'<think>.*', '', clean, flags=re.DOTALL).strip()

        print(f"\n[FINAL_RESPONSE]")
        print(clean if clean else "<<EMPTY AFTER STRIPPING>>")

asyncio.run(main())
