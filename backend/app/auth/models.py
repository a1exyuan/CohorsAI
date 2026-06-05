from datetime import datetime

from sqlalchemy.orm import Mapped, mapped_column

from app.core.crypto import EncryptedStr
from app.db.base import Base, TimestampMixin, UUIDMixin


class User(Base, UUIDMixin, TimestampMixin):
    __tablename__ = "users"

    email_encrypted: Mapped[str] = mapped_column(EncryptedStr, nullable=False)
    password_hash: Mapped[str] = mapped_column(nullable=False)
    nickname: Mapped[str] = mapped_column(nullable=False)
    avatar_url: Mapped[str | None] = mapped_column(default=None)
    tier: Mapped[str] = mapped_column(default="free", nullable=False)
    is_admin: Mapped[bool] = mapped_column(default=False, nullable=False)
    is_active: Mapped[bool] = mapped_column(default=True, nullable=False)
    deleted_at: Mapped[datetime | None] = mapped_column(default=None)
