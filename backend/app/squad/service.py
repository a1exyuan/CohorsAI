"""智囊团 CRUD 业务逻辑。"""

import json
from base64 import urlsafe_b64decode, urlsafe_b64encode
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import desc, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.models import User
from app.core.audit import audit_log
from app.core.exceptions import NotFound, PermissionDenied
from app.squad.models import AgentConfig, Squad
from app.squad.schemas import (
    AgentConfigIn,
    CreateSquadRequest,
    UpdateSquadRequest,
)

DEFAULT_LIMIT = 20
MAX_LIMIT = 100


def _encode_cursor(is_preset: bool, updated_at: datetime, squad_id: str) -> str:
    payload = json.dumps(
        {"isPreset": is_preset, "updatedAt": updated_at.isoformat(), "id": squad_id}
    )
    return urlsafe_b64encode(payload.encode()).decode()


def _decode_cursor(cursor: str) -> tuple[bool, datetime, str]:
    payload = json.loads(urlsafe_b64decode(cursor.encode()).decode())
    return (
        bool(payload["isPreset"]),
        datetime.fromisoformat(payload["updatedAt"]),
        payload["id"],
    )


def _validate_agent_configs(agent_configs: list[AgentConfigIn]) -> None:
    """约束：每个 squad 至少 1 host + 1 leader。"""
    roles = [a.role for a in agent_configs]
    if roles.count("host") < 1:
        raise PermissionDenied("智囊团至少需要 1 个 host")
    if roles.count("leader") < 1:
        raise PermissionDenied("智囊团至少需要 1 个 leader")


async def list_squads(
    db: AsyncSession,
    *,
    user_id: str,
    cursor: str | None = None,
    limit: int = DEFAULT_LIMIT,
) -> tuple[list[dict[str, Any]], str | None, bool]:
    limit = min(max(1, limit), MAX_LIMIT)

    base_query = (
        select(
            Squad.id,
            Squad.user_id,
            Squad.name,
            Squad.description,
            Squad.is_preset,
            Squad.created_at,
            Squad.updated_at,
            func.count(AgentConfig.id).label("agent_count"),
        )
        .outerjoin(
            AgentConfig,
            (AgentConfig.squad_id == Squad.id) & (AgentConfig.deleted_at.is_(None)),
        )
        .where(
            ((Squad.user_id == user_id) | (Squad.is_preset.is_(True)))
            & (Squad.deleted_at.is_(None))
        )
        .group_by(Squad.id)
        .order_by(desc(Squad.is_preset), desc(Squad.updated_at), desc(Squad.id))
        .limit(limit + 1)
    )

    if cursor:
        cursor_is_preset, cursor_updated_at, cursor_id = _decode_cursor(cursor)
        # 排序键 (is_preset DESC, updated_at DESC, id DESC) 字典序"在 cursor 之后"
        same_section = (Squad.is_preset.is_(cursor_is_preset)) & (
            (Squad.updated_at < cursor_updated_at)
            | ((Squad.updated_at == cursor_updated_at) & (Squad.id < cursor_id))
        )
        if cursor_is_preset:
            # cursor 在 preset 段：next 可能还在 preset 段（同段内更后位置），
            # 或已进 private 段（is_preset=False 全部）
            base_query = base_query.where(same_section | Squad.is_preset.is_(False))
        else:
            # cursor 已在 private 段：next 只能是同段更后位置
            base_query = base_query.where(same_section)

    rows = (await db.execute(base_query)).all()
    has_more = len(rows) > limit
    items = rows[:limit]

    next_cursor = None
    if has_more and items:
        last = items[-1]
        next_cursor = _encode_cursor(last.is_preset, last.updated_at, last.id)

    return [dict(row._mapping) for row in items], next_cursor, has_more


async def get_squad(
    db: AsyncSession,
    *,
    squad_id: str,
    user_id: str,
) -> Squad:
    squad = await db.get(Squad, squad_id)
    if not squad or squad.deleted_at is not None:
        raise NotFound("squad")

    if squad.user_id != user_id and not squad.is_preset:
        raise PermissionDenied("无权访问该智囊团")

    return squad


async def get_squad_with_agents(
    db: AsyncSession,
    *,
    squad_id: str,
    user_id: str,
) -> tuple[Squad, list[AgentConfig]]:
    """一次返回 squad + 已排序的 active agent_configs，用于 chat 编排。"""
    squad = await get_squad(db, squad_id=squad_id, user_id=user_id)
    agents = await list_agent_configs(db, squad_id=squad.id)
    return squad, agents


async def list_agent_configs(
    db: AsyncSession,
    *,
    squad_id: str,
) -> list[AgentConfig]:
    stmt = (
        select(AgentConfig)
        .where((AgentConfig.squad_id == squad_id) & (AgentConfig.deleted_at.is_(None)))
        .order_by(AgentConfig.sort_order, AgentConfig.id)
    )
    return list((await db.scalars(stmt)).all())


async def create_squad(
    db: AsyncSession,
    *,
    user: User,
    payload: CreateSquadRequest,
) -> Squad:
    _validate_agent_configs(payload.agent_configs)

    squad = Squad(
        user_id=user.id,
        name=payload.name,
        description=payload.description,
        is_preset=False,
    )
    db.add(squad)
    await db.flush()

    for idx, ac in enumerate(payload.agent_configs):
        db.add(
            AgentConfig(
                squad_id=squad.id,
                role=ac.role,
                name=ac.name,
                persona=ac.persona,
                model_alias=ac.model_alias,
                sort_order=idx,
            )
        )

    await db.flush()
    await audit_log(db, user_id=user.id, event_kind="squad.created", payload={"squad_id": squad.id})

    return squad


async def update_squad(
    db: AsyncSession,
    *,
    squad_id: str,
    user: User,
    payload: UpdateSquadRequest,
) -> Squad:
    squad = await db.get(Squad, squad_id)
    if not squad or squad.deleted_at is not None:
        raise NotFound("squad")
    if squad.user_id != user.id:
        raise PermissionDenied("无权修改该智囊团")

    if payload.name is not None:
        squad.name = payload.name
    if payload.description is not None:
        squad.description = payload.description

    if payload.agent_configs is not None:
        _validate_agent_configs(payload.agent_configs)
        await db.execute(
            update(AgentConfig)
            .where((AgentConfig.squad_id == squad.id) & (AgentConfig.deleted_at.is_(None)))
            .values(deleted_at=datetime.now(UTC))
        )
        for idx, ac in enumerate(payload.agent_configs):
            db.add(
                AgentConfig(
                    squad_id=squad.id,
                    role=ac.role,
                    name=ac.name,
                    persona=ac.persona,
                    model_alias=ac.model_alias,
                    sort_order=idx,
                )
            )

    await db.flush()
    await db.refresh(squad)
    return squad


async def delete_squad(
    db: AsyncSession,
    *,
    squad_id: str,
    user: User,
) -> None:
    squad = await db.get(Squad, squad_id)
    if not squad or squad.deleted_at is not None:
        raise NotFound("squad")

    if squad.is_preset:
        raise PermissionDenied("预置智囊团不可删除")
    if squad.user_id != user.id:
        raise PermissionDenied("无权删除该智囊团")

    now = datetime.now(UTC)
    squad.deleted_at = now
    await db.execute(
        update(AgentConfig)
        .where((AgentConfig.squad_id == squad.id) & (AgentConfig.deleted_at.is_(None)))
        .values(deleted_at=now)
    )

    await audit_log(db, user_id=user.id, event_kind="squad.deleted", payload={"squad_id": squad.id})


async def duplicate_squad(
    db: AsyncSession,
    *,
    squad_id: str,
    user: User,
) -> Squad:
    source = await db.get(Squad, squad_id)
    if not source or source.deleted_at is not None:
        raise NotFound("squad")

    if source.user_id != user.id and not source.is_preset:
        raise PermissionDenied("无权复制该智囊团")

    source_agents = await list_agent_configs(db, squad_id=source.id)

    new_squad = Squad(
        user_id=user.id,
        name=f"{source.name}（副本）",
        description=source.description,
        is_preset=False,
    )
    db.add(new_squad)
    await db.flush()

    for ac in source_agents:
        db.add(
            AgentConfig(
                squad_id=new_squad.id,
                role=ac.role,
                name=ac.name,
                persona=ac.persona,
                model_alias=ac.model_alias,
                sort_order=ac.sort_order,
            )
        )

    await db.flush()
    await audit_log(
        db,
        user_id=user.id,
        event_kind="squad.created",
        payload={"squad_id": new_squad.id, "duplicated_from": source.id},
    )

    return new_squad
