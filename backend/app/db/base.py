import uuid
from datetime import datetime

from sqlalchemy import DateTime, event, func
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

TZDateTime = DateTime(timezone=True)


class Base(DeclarativeBase):
    pass


@event.listens_for(Base, "init", propagate=True)
def _apply_column_defaults(target: Base, args: tuple, kwargs: dict) -> None:  # type: ignore[type-arg]
    """在实例化时应用列的 Python 端默认值（标量和可调用），无需等到 flush。"""
    mapper = target.__class__.__mapper__
    for col in mapper.columns:
        if col.key not in kwargs and col.default is not None:
            if col.default.is_scalar:
                kwargs[col.key] = col.default.arg  # type: ignore[attr-defined]
            elif col.default.is_callable:
                kwargs[col.key] = col.default.arg({})  # type: ignore[attr-defined]


class TimestampMixin:
    created_at: Mapped[datetime] = mapped_column(
        TZDateTime, server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        TZDateTime, server_default=func.now(), onupdate=func.now(), nullable=False
    )


class UUIDMixin:
    id: Mapped[str] = mapped_column(
        primary_key=True,
        default=lambda: str(uuid.uuid4()),
    )
