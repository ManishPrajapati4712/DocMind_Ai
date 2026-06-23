from backend.routes.auth import router as auth_router
from backend.routes.documents import router as documents_router
from backend.routes.chat import router as chat_router
from backend.routes.analytics import router as analytics_router
from backend.routes.profile import router as profile_router
from backend.routes.settings import router as settings_router

__all__ = [
    "auth_router", "documents_router", "chat_router",
    "analytics_router", "profile_router", "settings_router",
]
