"""群聊接口 Pydantic schema。"""

from pydantic import Field

from app.auth.schemas import BaseSchema


class ChatRequest(BaseSchema):
    squad_id: str = Field(..., description="智囊团 ID")
    message: str = Field(..., min_length=1, description="用户消息")
    session_id: str | None = Field(default=None, description="会话 ID，不传则创建新会话")
