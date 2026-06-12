"""群聊接口 Pydantic schema。"""

from datetime import datetime

from pydantic import ConfigDict, Field

from app.auth.schemas import BaseSchema


class ChatRequest(BaseSchema):
    squad_id: str = Field(..., description="智囊团 ID")
    message: str = Field(..., min_length=1, description="用户消息")
    session_id: str | None = Field(default=None, description="会话 ID，不传则创建新会话")


class SessionOut(BaseSchema):
    model_config = ConfigDict(
        alias_generator=BaseSchema.model_config["alias_generator"],
        populate_by_name=True,
        from_attributes=True,
    )

    id: str
    squad_id: str
    title: str | None
    status: str
    created_at: datetime
    updated_at: datetime


class MessageOut(BaseSchema):
    model_config = ConfigDict(
        alias_generator=BaseSchema.model_config["alias_generator"],
        populate_by_name=True,
        from_attributes=True,
    )

    id: str
    session_id: str
    seq: int
    role: str
    agent_config_id: str | None
    content: str
    message_type: str
    created_at: datetime
