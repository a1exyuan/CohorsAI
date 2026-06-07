from datetime import datetime

from sqlalchemy import ForeignKey, Index
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin, TZDateTime, UUIDMixin


class Squad(Base, UUIDMixin, TimestampMixin):
    __tablename__ = "squads"
    __table_args__ = (Index("ix_squads_user_updated", "user_id", "updated_at"),)

    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), nullable=False)
    name: Mapped[str] = mapped_column(nullable=False)
    description: Mapped[str | None] = mapped_column(default=None)
    is_preset: Mapped[bool] = mapped_column(default=False, nullable=False)
    deleted_at: Mapped[datetime | None] = mapped_column(TZDateTime, default=None)


class AgentConfig(Base, UUIDMixin, TimestampMixin):
    __tablename__ = "agent_configs"
    __table_args__ = (Index("ix_agent_configs_squad_sort", "squad_id", "sort_order"),)

    squad_id: Mapped[str] = mapped_column(ForeignKey("squads.id"), nullable=False)
    role: Mapped[str] = mapped_column(nullable=False)
    name: Mapped[str] = mapped_column(nullable=False)
    persona: Mapped[str] = mapped_column(nullable=False)
    model_alias: Mapped[str | None] = mapped_column(default=None)
    sort_order: Mapped[int] = mapped_column(default=0, nullable=False)
    deleted_at: Mapped[datetime | None] = mapped_column(TZDateTime, default=None)
