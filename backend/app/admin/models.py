from datetime import datetime

from sqlalchemy import ForeignKey, Index
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin, TZDateTime, UUIDMixin


class AuditLog(Base, UUIDMixin, TimestampMixin):
    __tablename__ = "audit_logs"
    __table_args__ = (
        Index("ix_audit_logs_user_occurred", "user_id", "occurred_at"),
        Index("ix_audit_logs_event_occurred", "event_kind", "occurred_at"),
    )

    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), nullable=False)
    event_kind: Mapped[str] = mapped_column(nullable=False)
    payload: Mapped[dict[str, object] | None] = mapped_column(JSONB, default=None)
    occurred_at: Mapped[datetime] = mapped_column(TZDateTime, nullable=False)
