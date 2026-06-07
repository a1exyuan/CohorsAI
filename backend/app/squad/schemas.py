from datetime import datetime
from typing import Literal

from pydantic import ConfigDict, Field

from app.auth.schemas import BaseSchema


class AgentConfigIn(BaseSchema):
    role: Literal["host", "member", "leader"] = Field(..., description="角色")
    name: str = Field(..., min_length=1, max_length=20, description="显示名")
    persona: str = Field(..., min_length=1, max_length=2000, description="人设 prompt")
    model_alias: str | None = Field(default=None, description="模型角色别名，null 走默认")


class AgentConfigOut(BaseSchema):
    model_config = ConfigDict(
        alias_generator=BaseSchema.model_config["alias_generator"],
        populate_by_name=True,
        from_attributes=True,
    )

    id: str
    role: str
    name: str
    persona: str
    model_alias: str | None
    sort_order: int


class SquadOutSummary(BaseSchema):
    """list 接口用的摘要：不含 agent_configs，只给 agentCount。"""

    model_config = ConfigDict(
        alias_generator=BaseSchema.model_config["alias_generator"],
        populate_by_name=True,
    )

    id: str
    user_id: str
    name: str
    description: str | None
    is_preset: bool
    agent_count: int
    created_at: datetime
    updated_at: datetime


class SquadOut(BaseSchema):
    """详情接口用：含 agent_configs。"""

    model_config = ConfigDict(
        alias_generator=BaseSchema.model_config["alias_generator"],
        populate_by_name=True,
    )

    id: str
    user_id: str
    name: str
    description: str | None
    is_preset: bool
    agent_configs: list[AgentConfigOut]
    created_at: datetime
    updated_at: datetime


class CreateSquadRequest(BaseSchema):
    name: str = Field(..., min_length=1, max_length=50, description="智囊团名称")
    description: str | None = Field(default=None, max_length=200, description="简介")
    agent_configs: list[AgentConfigIn] = Field(
        ...,
        min_length=2,
        max_length=10,
        description="agent 列表，至少 1 host + 1 leader",
    )


class UpdateSquadRequest(BaseSchema):
    name: str | None = Field(default=None, min_length=1, max_length=50)
    description: str | None = Field(default=None, max_length=200)
    agent_configs: list[AgentConfigIn] | None = Field(
        default=None,
        min_length=2,
        max_length=10,
        description="若传则全量替换，老 agent_configs 软删",
    )
