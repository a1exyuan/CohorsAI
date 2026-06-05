from datetime import UTC, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.models import User, UserSession
from app.core.audit import audit_log
from app.core.config import settings
from app.core.exceptions import AuthError, ConflictError
from app.core.security import (
    create_session_token,
    hash_password,
    hash_token,
    verify_password,
)


def _email_hash(email: str) -> str:
    import hashlib

    return hashlib.sha256(email.lower().strip().encode()).hexdigest()


async def register_user(
    db: AsyncSession,
    *,
    email: str,
    password: str,
    nickname: str,
) -> tuple[User, str]:
    email_h = _email_hash(email)
    existing = await db.scalar(select(User).where(User.email_hash == email_h))
    if existing:
        raise ConflictError(
            code="CONFLICT_EMAIL_EXISTS",
            message="该邮箱已注册，请直接登录",
        )

    user = User(
        email_encrypted=email,
        email_hash=email_h,
        password_hash=hash_password(password),
        nickname=nickname,
    )
    db.add(user)
    await db.flush()

    await audit_log(db, user_id=user.id, event_kind="auth.register", payload={"tier": user.tier})

    token = create_session_token()
    session = UserSession(
        user_id=user.id,
        token_hash=hash_token(token),
        expires_at=datetime.now(UTC) + timedelta(seconds=settings.session_max_age_seconds),
    )
    db.add(session)

    return user, token


async def login_user(
    db: AsyncSession,
    *,
    email: str,
    password: str,
) -> tuple[User, str]:
    user = await db.scalar(select(User).where(User.email_hash == _email_hash(email)))
    if not user or not verify_password(password, user.password_hash):
        raise AuthError("AUTH_INVALID_CREDENTIALS", "邮箱或密码不正确")

    if not user.is_active or user.deleted_at is not None:
        raise AuthError("AUTH_INVALID_CREDENTIALS", "账号已被禁用")

    await audit_log(db, user_id=user.id, event_kind="auth.login")

    token = create_session_token()
    session = UserSession(
        user_id=user.id,
        token_hash=hash_token(token),
        expires_at=datetime.now(UTC) + timedelta(seconds=settings.session_max_age_seconds),
    )
    db.add(session)

    return user, token


async def logout_user(
    db: AsyncSession,
    *,
    user: User,
    token: str,
) -> None:
    token_hash = hash_token(token)
    session_row = await db.scalar(select(UserSession).where(UserSession.token_hash == token_hash))
    if session_row:
        await db.delete(session_row)

    await audit_log(db, user_id=user.id, event_kind="auth.logout")
