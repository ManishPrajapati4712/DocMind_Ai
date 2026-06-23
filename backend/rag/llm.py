"""
Ollama LLM wrapper with streaming support.
"""
from __future__ import annotations
import logging
from langchain_ollama import OllamaLLM
from backend.config import settings


logger = logging.getLogger(__name__)

_llm: OllamaLLM | None = None


def get_llm(streaming: bool = False) -> OllamaLLM:
    return OllamaLLM(
        base_url=settings.OLLAMA_BASE_URL,
        model=settings.OLLAMA_MODEL,
        temperature=0.0,   # deterministic — accuracy over creativity
        num_predict=1024,
        streaming=streaming,
    )


async def check_ollama_health() -> dict:
    """Check if Ollama is running and has the required model."""
    import httpx
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            resp = await client.get(f"{settings.OLLAMA_BASE_URL}/api/tags")
            if resp.status_code == 200:
                data = resp.json()
                models = [m["name"] for m in data.get("models", [])]
                has_main = any(settings.OLLAMA_MODEL in m for m in models)
                has_embed = any(settings.OLLAMA_EMBED_MODEL in m for m in models)
                return {
                    "ollama_running": True,
                    "available_models": models,
                    "main_model_available": has_main,
                    "embed_model_available": has_embed,
                    "setup_required": not (has_main and has_embed),
                    "setup_commands": [] if (has_main and has_embed) else [
                        f"ollama pull {settings.OLLAMA_MODEL}" if not has_main else None,
                        f"ollama pull {settings.OLLAMA_EMBED_MODEL}" if not has_embed else None,
                    ],
                }
    except Exception as e:
        return {
            "ollama_running": False,
            "error": str(e),
            "setup_required": True,
            "setup_commands": [
                "# Install Ollama from https://ollama.ai",
                f"ollama pull {settings.OLLAMA_MODEL}",
                f"ollama pull {settings.OLLAMA_EMBED_MODEL}",
            ],
        }
