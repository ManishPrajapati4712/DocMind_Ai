"""
DocMind AI Pro — FastAPI Main Application
"""
from __future__ import annotations
import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from backend.config import settings
from backend.models import init_db
from backend.routes import (
    auth_router, documents_router, chat_router,
    analytics_router, profile_router, settings_router,
)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)-8s  %(name)s  %(message)s",
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup and shutdown events."""
    import asyncio
    logger.info("🚀 DocMind AI Pro starting up...")

    # Ensure directories exist
    settings.ensure_dirs()

    # Initialize database tables
    try:
        await init_db()
        logger.info("✅ Database initialized")
    except Exception as e:
        logger.error(f"❌ Database init failed: {e}")

    # Run startup sync (repair stuck docs, evict stale stores)
    try:
        from backend.models.base import AsyncSessionLocal
        from backend.utils.sync_manager import run_startup_sync, run_periodic_sync
        async with AsyncSessionLocal() as db:
            sync_summary = await run_startup_sync(db)
            logger.info(f"✅ Startup sync: {sync_summary}")
        # Launch periodic eviction as a background task
        _periodic_sync_task = asyncio.create_task(run_periodic_sync(interval_seconds=600))
    except Exception as e:
        logger.warning(f"⚠️  Startup sync skipped: {e}")
        _periodic_sync_task = None

    # Check Ollama availability (non-blocking)
    from backend.rag.llm import check_ollama_health
    health = await check_ollama_health()
    if health.get("ollama_running"):
        if health.get("setup_required"):
            logger.warning("⚠️  Ollama is running but models need to be pulled:")
            for cmd in health.get("setup_commands", []):
                if cmd:
                    logger.warning(f"    → {cmd}")
        else:
            logger.info(f"✅ Ollama ready: {settings.OLLAMA_MODEL}, {settings.OLLAMA_EMBED_MODEL}")
    else:
        logger.warning("⚠️  Ollama not running. Chat features will be unavailable.")
        logger.warning("    Install from https://ollama.ai and run:")
        logger.warning(f"    ollama pull {settings.OLLAMA_MODEL}")
        logger.warning(f"    ollama pull {settings.OLLAMA_EMBED_MODEL}")

    yield

    # Cancel background sync on shutdown
    if _periodic_sync_task and not _periodic_sync_task.done():
        _periodic_sync_task.cancel()
    logger.info("👋 DocMind AI Pro shutting down")


# ── App Instance ──────────────────────────────────────────────────────────────
app = FastAPI(
    title="DocMind AI Pro",
    description="Multi-User SaaS AI Workspace — FastAPI Backend",
    version=settings.APP_VERSION,
    lifespan=lifespan,
    docs_url="/api/docs",
    redoc_url="/api/redoc",
    openapi_url="/api/openapi.json",
)


# ── CORS ──────────────────────────────────────────────────────────────────────
# In development, allow all origins so any localhost port works seamlessly.
# In production, restrict to the explicit CORS_ORIGINS list.
_cors_origins = ["*"] if settings.DEBUG else settings.CORS_ORIGINS

app.add_middleware(
    CORSMiddleware,
    allow_origins=_cors_origins,
    allow_credentials=False if "*" in _cors_origins else True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["Content-Disposition"],
)


# ── Static Files (avatars & uploads) ─────────────────────────────────────────
uploads_dir = Path(settings.UPLOAD_DIR)
uploads_dir.mkdir(parents=True, exist_ok=True)
app.mount("/uploads", StaticFiles(directory=str(uploads_dir)), name="uploads")


# ── Routers ───────────────────────────────────────────────────────────────────
API_PREFIX = "/api/v1"

app.include_router(auth_router, prefix=API_PREFIX)
app.include_router(documents_router, prefix=API_PREFIX)
app.include_router(chat_router, prefix=API_PREFIX)
app.include_router(analytics_router, prefix=API_PREFIX)
app.include_router(profile_router, prefix=API_PREFIX)
app.include_router(settings_router, prefix=API_PREFIX)


# ── Health Check ──────────────────────────────────────────────────────────────
@app.get("/api/health")
async def health():
    from backend.rag.llm import check_ollama_health
    ollama = await check_ollama_health()
    return {
        "status": "ok",
        "app": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "ollama": ollama,
    }


@app.get("/")
async def root():
    return {
        "message": "DocMind AI Pro API",
        "docs": "/api/docs",
        "health": "/api/health",
    }
