#!/usr/bin/env python3
"""
DocMind AI Pro — Backend startup script.
Checks all prerequisites before starting FastAPI.
"""
import subprocess
import sys
import os
import httpx


def check(label: str, ok: bool, fix: str = ""):
    status = "✅" if ok else "❌"
    print(f"  {status} {label}")
    if not ok and fix:
        print(f"      → {fix}")
    return ok


def main():
    print("\n🔍 DocMind AI Pro — Pre-flight check\n")
    all_ok = True

    # Python version
    ver = sys.version_info
    ok = ver >= (3, 12)
    all_ok &= check(f"Python {ver.major}.{ver.minor}", ok, "Install Python 3.12+")

    # Required packages
    for pkg in ["fastapi", "uvicorn", "sqlalchemy", "langchain", "faiss"]:
        try:
            __import__(pkg.replace("-", "_"))
            check(f"Package: {pkg}", True)
        except ImportError:
            check(f"Package: {pkg}", False, f"pip install -r backend/requirements.txt")
            all_ok = False

    # PostgreSQL
    try:
        import asyncpg
        import asyncio
        from backend.config import settings

        async def check_db():
            conn = await asyncpg.connect(
                host="localhost", port=5432,
                user="postgres", password="postgres", database="docmind"
            )
            await conn.close()
            return True

        asyncio.run(check_db())
        check("PostgreSQL (docmind database)", True)
    except Exception as e:
        check("PostgreSQL (docmind database)", False, f"Start PostgreSQL and create 'docmind' DB: {e}")
        all_ok = False

    # Ollama
    try:
        resp = httpx.get("http://localhost:11434/api/tags", timeout=3)
        if resp.status_code == 200:
            models = [m["name"] for m in resp.json().get("models", [])]
            has_chat = any("qwen3:8b" in m for m in models)
            has_embed = any("nomic-embed-text" in m for m in models)
            check(f"Ollama server", True)
            check(f"Model: qwen3:8b", has_chat, "ollama pull qwen3:8b")
            check(f"Model: nomic-embed-text", has_embed, "ollama pull nomic-embed-text")
            if not has_chat or not has_embed:
                all_ok = False
        else:
            check("Ollama server", False, "Start Ollama: ollama serve")
            all_ok = False
    except Exception:
        check("Ollama server", False, "Install from https://ollama.ai then: ollama serve")
        all_ok = False

    print()
    if all_ok:
        print("✨ All checks passed! Starting backend...\n")
        os.execvp("uvicorn", ["uvicorn", "backend.main:app", "--reload", "--port", "8000", "--host", "0.0.0.0"])
    else:
        print("⚠️  Some checks failed. Fix the issues above, then run again.")
        print("   Or force-start with: uvicorn backend.main:app --reload --port 8000\n")
        sys.exit(1)


if __name__ == "__main__":
    # Add project root to path
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)) + "/..")
    main()
