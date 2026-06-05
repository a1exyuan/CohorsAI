from collections.abc import AsyncGenerator
from datetime import UTC, datetime, timedelta

from fastapi import Cookie, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.models import User, UserSession
from app.core.config import settings
from app.core.exceptions import AuthError
from app.core.security import hash_token
from app.db.session import AsyncSessionFactory


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    async with AsyncSessionFactory() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise


async def get_current_user(
    db: AsyncSession = Depends(get_db),
    cohors_session: str | None = Cookie(default=None),
) -> User:
    if not cohors_session:
        raise AuthError("AUTH_TOKEN_INVALID", "请先登录")

    token_hash = hash_token(cohors_session)
    stmt = select(UserSession).where(UserSession.token_hash == token_hash)
    session_row = await db.scalar(stmt)

    if not session_row:
        raise AuthError("AUTH_TOKEN_INVALID", "登录凭证无效")

    if session_row.expires_at < datetime.now(UTC):
        await db.delete(session_row)
        raise AuthError("AUTH_TOKEN_EXPIRED", "登录已过期，请重新登录")

    user = await db.get(User, session_row.user_id)
    if not user or not user.is_active or user.deleted_at is not None:
        raise AuthError("AUTH_TOKEN_INVALID", "用户不存在或已禁用")

    session_row.expires_at = datetime.now(UTC) + timedelta(seconds=settings.session_max_age_seconds)

    return user
