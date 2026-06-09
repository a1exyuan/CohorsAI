"""智囊团 CRUD 接口（API_CONTRACT §13.2）。"""

from typing import Any

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.models import User
from app.core.deps import get_current_user, get_db
from app.core.responses import success_response
from app.squad import service
from app.squad.schemas import (
    AgentConfigOut,
    CreateSquadRequest,
    SquadOut,
    SquadOutSummary,
    UpdateSquadRequest,
)

router = APIRouter(prefix="/squads", tags=["squads"])


def _squad_to_out(squad: object, agent_configs: list[Any]) -> dict[str, Any]:
    from app.squad.models import Squad

    assert isinstance(squad, Squad)
    return SquadOut(
        id=squad.id,
        user_id=squad.user_id,
        name=squad.name,
        description=squad.description,
        is_preset=squad.is_preset,
        agent_configs=[AgentConfigOut.model_validate(ac) for ac in agent_configs],
        created_at=squad.created_at,
        updated_at=squad.updated_at,
    ).model_dump(by_alias=True, mode="json")


@router.get(
    "",
    summary="列出智囊团",
    description="返回当前用户能看到的智囊团（自己创建的 + 官方预置），cursor 分页。",
)
async def list_squads(
    request: Request,
    cursor: str | None = Query(default=None, description="上次响应的 nextCursor"),
    limit: int = Query(default=20, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    items, next_cursor, has_more = await service.list_squads(
        db, user_id=current_user.id, cursor=cursor, limit=limit
    )
    return success_response(
        request,
        {
            "items": [
                SquadOutSummary(
                    id=row["id"],
                    user_id=row["user_id"],
                    name=row["name"],
                    description=row["description"],
                    is_preset=row["is_preset"],
                    agent_count=row["agent_count"],
                    created_at=row["created_at"],
                    updated_at=row["updated_at"],
                ).model_dump(by_alias=True, mode="json")
                for row in items
            ],
            "pagination": {
                "nextCursor": next_cursor,
                "prevCursor": None,
                "hasMore": has_more,
                "limit": limit,
            },
        },
    )


@router.get(
    "/{squad_id}",
    summary="获取智囊团详情",
    description="返回 squad 信息含完整 agentConfigs 列表。",
    responses={404: {"description": "智囊团不存在"}, 403: {"description": "无权访问"}},
)
async def get_squad(
    squad_id: str,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    squad = await service.get_squad(db, squad_id=squad_id, user_id=current_user.id)
    agents = await service.list_agent_configs(db, squad_id=squad.id)
    return success_response(request, _squad_to_out(squad, agents))


@router.post(
    "",
    summary="创建智囊团",
    description="创建私有智囊团。需含至少 1 host + 1 leader。",
    status_code=201,
)
async def create_squad(
    body: CreateSquadRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    squad = await service.create_squad(db, user=current_user, payload=body)
    agents = await service.list_agent_configs(db, squad_id=squad.id)
    return success_response(request, _squad_to_out(squad, agents))


@router.patch(
    "/{squad_id}",
    summary="更新智囊团",
    description="部分更新。若传 agentConfigs 数组则全量替换（老的软删）。",
    responses={404: {"description": "不存在"}, 403: {"description": "无权修改"}},
)
async def update_squad(
    squad_id: str,
    body: UpdateSquadRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    squad = await service.update_squad(db, squad_id=squad_id, user=current_user, payload=body)
    agents = await service.list_agent_configs(db, squad_id=squad.id)
    return success_response(request, _squad_to_out(squad, agents))


@router.delete(
    "/{squad_id}",
    summary="删除智囊团",
    description="软删（30 天后由定时任务物理删）。is_preset=true 拒绝。",
    responses={404: {"description": "不存在"}, 403: {"description": "无权删除或预置"}},
)
async def delete_squad(
    squad_id: str,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    await service.delete_squad(db, squad_id=squad_id, user=current_user)
    return success_response(request, None)


@router.post(
    "/{squad_id}/duplicate",
    summary="复制智囊团",
    description="复制为当前用户的私有 squad，name 自动加（副本）。",
    status_code=201,
    responses={404: {"description": "不存在"}, 403: {"description": "无权复制"}},
)
async def duplicate_squad(
    squad_id: str,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    new_squad = await service.duplicate_squad(db, squad_id=squad_id, user=current_user)
    agents = await service.list_agent_configs(db, squad_id=new_squad.id)
    return success_response(request, _squad_to_out(new_squad, agents))
