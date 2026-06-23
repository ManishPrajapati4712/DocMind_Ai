"""
RAG Pipeline Full Test
Runs 4 questions directly through qa_chain answer_question()
and validates results.
"""
import asyncio
import sys
import os

sys.stdout.reconfigure(encoding='utf-8')

# Must match the real user in the DB / FAISS index
USER_ID = "10949dd8-b7b9-4b5a-af9c-34dde747b931"

TESTS = [
    {
        "question": "What is my name?",
        "expected_contains": "rahul sharma",
        "must_not_contain": ["This information was not found"],
    },
    {
        "question": "What is my favorite sport?",
        "expected_contains": "cricket",
        "must_not_contain": ["This information was not found"],
    },
    {
        "question": "Who is my favorite player?",
        "expected_contains": "virat kohli",
        "must_not_contain": ["This information was not found"],
    },
    {
        "question": "Compare my projects and tell me which one is the most complex.",
        # The document lists 3 projects but no complexity data.
        # With the updated prompt, the model must describe the projects
        # from context rather than refusing. We verify at least one
        # project name appears and no hallucination phrase is used.
        "expected_contains": "smart attendance",   # project name from context
        "must_not_contain": ["based on logical reasoning", "typically", "generally"],
    },
]

DIVIDER = "=" * 70


async def run_tests():
    print(DIVIDER)
    print("RAG PIPELINE FULL TEST")
    print(DIVIDER)

    from backend.rag.qa_chain import answer_question
    from backend.rag.vector_store import get_user_store

    # Verify FAISS state first
    store = get_user_store(USER_ID)
    ntotal = store.index.ntotal if store.index else 0
    print(f"\n[FAISS_LOAD] user={USER_ID}")
    print(f"[FAISS_LOAD] vectors={ntotal}  metadata={len(store.metadata)}")
    if ntotal == 0:
        print("[FAISS_LOAD] ERROR: No vectors! Re-upload your document first.")
        sys.exit(1)
    print(f"[FAISS_LOAD] OK\n")

    passed = 0
    failed = 0

    for i, test in enumerate(TESTS, 1):
        q = test["question"]
        print(f"{DIVIDER}")
        print(f"TEST {i}: {q}")
        print(DIVIDER)

        result = await answer_question(
            user_id=USER_ID,
            question=q,
            language="en",
            k=5,
        )

        answer  = result["answer"]
        sources = result["sources"]

        print(f"[ANSWER] {answer!r}")
        print(f"[SOURCES] {len(sources)} source(s) returned")
        for s in sources:
            print(f"  - {s.get('document_name')} | Para {s.get('paragraph')} | score={s.get('score')}")

        # Validate
        ok = True
        answer_lower = answer.lower()

        expected = test["expected_contains"]
        if expected.lower() not in answer_lower:
            print(f"\n  ✗ FAIL: expected to contain {expected!r}")
            print(f"         got: {answer!r}")
            ok = False

        for bad in test.get("must_not_contain", []):
            if bad.lower() in answer_lower:
                print(f"\n  ✗ FAIL: answer must NOT contain {bad!r}")
                ok = False

        # <think> tag check
        if "<think>" in answer or "</think>" in answer:
            print(f"\n  ✗ FAIL: <think> tags leaked into answer!")
            ok = False

        if ok:
            print(f"\n  ✓ PASS")
            passed += 1
        else:
            failed += 1

        print()

    print(DIVIDER)
    print(f"RESULTS: {passed}/{len(TESTS)} passed, {failed}/{len(TESTS)} failed")
    print(DIVIDER)

    if failed > 0:
        sys.exit(1)


asyncio.run(run_tests())
