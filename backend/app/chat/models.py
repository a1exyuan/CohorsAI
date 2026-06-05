from datetime import datetime

from sqlalchemy import ForeignKey, Index, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.core.crypto import EncryptedStr
from app.db.base import Base, TimestampMixin, UUIDMixin


class Session(Base, UUIDMixin, TimestampMixin):
    __tablename__ = "sessions"
    __table_args__ = (
        Index("ix_sessions_user_updated", "user_id", "updated_at"),
    )

    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), nullable=False)
    squad_id: Mapped[str] = mapped_column(ForeignKey("squads.id"), nullable=False)
    title: Mapped[str | None] = mapped_column(default=None)
    status: Mapped[str] = mapped_column(default="active", nullable=False)
    deleted_at: Mapped[datetime | None] = mapped_column(default=None)


class Message(Base, UUIDMixin):
    __tablename__ = "messages"
    __table_args__ = (
        UniqueConstraint("session_id", "seq", name="uq_messages_session_seq"),
        Index("ix_messages_session_seq", "session_id", "seq"),
        Index("ix_messages_session_created", "session_id", "created_at"),
    )

    session_id: Mapped[str] = mapped_column(ForeignKey("sessions.id"), nullable=False)
    seq: Mapped[int] = mapped_column(nullable=False)
    role: Mapped[str] = mapped_column(nullable=False)
    agent_config_id: Mapped[str | None] = mapped_column(
        ForeignKey("agent_configs.id"), default=None
    )
    content_encrypted: Mapped[str] = mapped_column(EncryptedStr, nullable=False)
    message_type: Mapped[str] = mapped_column(default="text", nullable=False)
    metadata_: Mapped[dict[str, object] | None] = mapped_column(
        "metadata", JSONB, default=None
    )
    created_at: Mapped[datetime] = mapped_column(
        server_default="now()", nullable=False
    )
