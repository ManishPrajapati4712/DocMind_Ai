import uuid
from datetime import datetime
from sqlalchemy import String, DateTime, func, Boolean, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.dialects.postgresql import UUID
from backend.models.base import Base


class UserSettings(Base):
    __tablename__ = "settings"

    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    theme: Mapped[str] = mapped_column(String(20), nullable=False, default="dark")
    language: Mapped[str] = mapped_column(String(10), nullable=False, default="en")
    voice_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    notifications_email: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    notifications_push: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    privacy_share_data: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    privacy_analytics: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    def to_dict(self):
        return {
            "theme": self.theme,
            "language": self.language,
            "voice_enabled": self.voice_enabled,
            "notifications": {
                "email": self.notifications_email,
                "push": self.notifications_push,
            },
            "privacy": {
                "share_data": self.privacy_share_data,
                "analytics": self.privacy_analytics,
            },
        }


class Notification(Base):
    __tablename__ = "notifications"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    type: Mapped[str] = mapped_column(String(20), nullable=False)  # success|error|warning|info
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    message: Mapped[str] = mapped_column(String(1000), nullable=False)
    read: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    def to_dict(self):
        return {
            "id": str(self.id),
            "type": self.type,
            "title": self.title,
            "message": self.message,
            "read": self.read,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }
