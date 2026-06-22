"""群聊业务逻辑（session 管理、消息持久化、上下文构建）。"""

import json
from base64 import urlsafe_b64decode, urlsafe_b64encode
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import desc, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.models import User
from app.chat.engine import AgentSpec, SquadContext
from app.chat.models import Message, Session
from app.core.exceptions import ConflictError, NotFound, PermissionDenied
from app.db.session import AsyncSessionFactory
from app.squad.models import AgentConfig

DEFAULT_LIMIT = 20
MAX_LIMIT = 100


def build_squad_context(squad_id: str, squad_name: str, agents: list[AgentConfig]) -> SquadContext:
    return SquadContext(
        squad_id=squad_id,
        name=squad_name,
        agents=tuple(
            AgentSpec(id=a.id, role=a.role, name=a.name, persona=a.persona) for a in agents
        ),
    )


async def resolve_session(
    db: AsyncSession,
    *,
    user: User,
    squad_id: str,
    session_id: str | None,
) -> Session:
    """校验或创建 session。失败抛 CohorsException。"""
    if session_id is None:
        session = Session(user_id=user.id, squad_id=squad_id)
        db.add(session)
        # 注意：此处显式 commit，违反 BACKEND_GUIDE「service 只 flush」一般规则。
        # SSE 流式场景下，session 必须在 generator 启动前落库，否则后续写消息时
        # session_id 不存在会触发外键约束。StreamingResponse 的 get_db 清理在
        # generator 结束后才 commit，来不及。
        await db.commit()
        await db.refresh(session)
        return session

    existing = await db.get(Session, session_id)
    if not existing or existing.deleted_at is not None:
        raise NotFound("session")
    if existing.user_id != user.id:
        raise PermissionDenied("无权访问该会话")
    if existing.squad_id != squad_id:
        raise ConflictError(
            code="CONFLICT_SESSION_SQUAD_MISMATCH",
            message="会话与智囊团不匹配",
        )
    return existing


async def save_user_message(session_id: str, content: str) -> None:
    async with AsyncSessionFactory() as db:
        seq = await db.scalar(
            select(func.coalesce(func.max(Message.seq), 0)).where(Message.session_id == session_id)
        )
        msg = Message(
            session_id=session_id,
            seq=(seq or 0) + 1,
            role="user",
            content_encrypted=content,
            message_type="text",
        )
        db.add(msg)
        await db.commit()


async def save_agent_messages(session_id: str, messages_to_save: list[dict[str, Any]]) -> None:
    if not messages_to_save:
        return
    async with AsyncSessionFactory() as db:
        seq_start = await db.scalar(
            select(func.coalesce(func.max(Message.seq), 0)).where(Message.session_id == session_id)
        )
        seq = (seq_start or 0) + 1
        for m in messages_to_save:
            db.add(
                Message(
                    session_id=session_id,
                    seq=seq,
                    role="assistant",
                    agent_config_id=m.get("agent_config_id"),
                    content_encrypted=m["content"],
                    message_type=m["message_type"],
                )
            )
            seq += 1
        await db.commit()


def _encode_session_cursor(updated_at: datetime, session_id: str) -> str:
    payload = json.dumps({"updatedAt": updated_at.isoformat(), "id": session_id})
    return urlsafe_b64encode(payload.encode()).decode()


def _decode_session_cursor(cursor: str) -> tuple[datetime, str]:
    payload = json.loads(urlsafe_b64decode(cursor.encode()).decode())
    return datetime.fromisoformat(payload["updatedAt"]), payload["id"]


def _encode_message_cursor(seq: int, message_id: str) -> str:
    payload = json.dumps({"seq": seq, "id": message_id})
    return urlsafe_b64encode(payload.encode()).decode()


def _decode_message_cursor(cursor: str) -> tuple[int, str]:
    payload = json.loads(urlsafe_b64decode(cursor.encode()).decode())
    return int(payload["seq"]), payload["id"]


async def list_sessions(
    db: AsyncSession,
    *,
    user_id: str,
    cursor: str | None = None,
    limit: int = DEFAULT_LIMIT,
) -> tuple[list[Session], str | None, bool]:
    limit = min(max(1, limit), MAX_LIMIT)

    query = (
        select(Session)
        .where((Session.user_id == user_id) & (Session.deleted_at.is_(None)))
        .order_by(desc(Session.updated_at), desc(Session.id))
        .limit(limit + 1)
    )

    if cursor:
        cursor_updated_at, cursor_id = _decode_session_cursor(cursor)
        query = query.where(
            (Session.updated_at < cursor_updated_at)
            | ((Session.updated_at == cursor_updated_at) & (Session.id < cursor_id))
        )

    rows = (await db.scalars(query)).all()
    has_more = len(rows) > limit
    items = list(rows[:limit])

    next_cursor = None
    if has_more and items:
        last = items[-1]
        next_cursor = _encode_session_cursor(last.updated_at, last.id)

    return items, next_cursor, has_more


async def get_session(
    db: AsyncSession,
    *,
    session_id: str,
    user_id: str,
) -> Session:
    session = await db.get(Session, session_id)
    if not session or session.deleted_at is not None:
        raise NotFound("session")
    if session.user_id != user_id:
        raise PermissionDenied("无权访问该会话")
    return session


async def list_messages(
    db: AsyncSession,
    *,
    session_id: str,
    user_id: str,
    cursor: str | None = None,
    limit: int = DEFAULT_LIMIT,
) -> tuple[list[Message], str | None, bool]:
    await get_session(db, session_id=session_id, user_id=user_id)

    limit = min(max(1, limit), MAX_LIMIT)

    query = (
        select(Message)
        .where(Message.session_id == session_id)
        .order_by(Message.seq, Message.id)
        .limit(limit + 1)
    )

    if cursor:
        cursor_seq, cursor_id = _decode_message_cursor(cursor)
        query = query.where(
            (Message.seq > cursor_seq) | ((Message.seq == cursor_seq) & (Message.id > cursor_id))
        )

    rows = (await db.scalars(query)).all()
    has_more = len(rows) > limit
    items = list(rows[:limit])

    next_cursor = None
    if has_more and items:
        last = items[-1]
        next_cursor = _encode_message_cursor(last.seq, last.id)

    return items, next_cursor, has_more


async def delete_session(
    db: AsyncSession,
    *,
    session_id: str,
    user_id: str,
) -> None:
    session = await get_session(db, session_id=session_id, user_id=user_id)
    session.deleted_at = datetime.now(UTC)
