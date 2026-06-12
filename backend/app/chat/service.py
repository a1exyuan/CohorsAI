"""群聊业务逻辑（session 管理、消息持久化、上下文构建）。"""

from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.models import User
from app.chat.engine import AgentSpec, SquadContext
from app.chat.models import Message, Session
from app.core.exceptions import ConflictError, NotFound, PermissionDenied
from app.db.session import AsyncSessionFactory
from app.squad.models import AgentConfig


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
