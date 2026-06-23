"""群聊编排引擎：squad context 数据结构 + ChatState。

之前用模块全局 SQUAD_CONFIG，限制只能跑硬编码的测试 squad。
现在改为 SquadContext，从 DB 加载实际 squad 的 agents 后传入 graph。

ChatState 放在 __init__.py 避免 graph.py ↔ nodes.py 循环导入。
"""

from dataclasses import dataclass
from typing import Annotated

from langchain_core.messages import BaseMessage
from langgraph.graph.message import add_messages
from typing_extensions import TypedDict


class ChatState(TypedDict):
    messages: Annotated[list[BaseMessage], add_messages]
    next_agent: str
    turn_count: int
    squad_context: "SquadContext"
    search_query: str
    search_target: str
    search_failed_count: int
    leader_critique: str
    speak_count: dict[str, int]  # agent_id → 已发言次数（程序化校验用）


@dataclass(frozen=True)
class AgentSpec:
    id: str
    role: str  # host / member / leader
    name: str
    persona: str


@dataclass(frozen=True)
class SquadContext:
    squad_id: str
    name: str
    agents: tuple[AgentSpec, ...]

    @property
    def host(self) -> AgentSpec:
        from app.core.exceptions import NotFound

        for a in self.agents:
            if a.role == "host":
                return a
        raise NotFound("host agent config")

    @property
    def leader(self) -> AgentSpec:
        from app.core.exceptions import NotFound

        for a in self.agents:
            if a.role == "leader":
                return a
        raise NotFound("leader agent config")

    @property
    def members(self) -> tuple[AgentSpec, ...]:
        return tuple(a for a in self.agents if a.role == "member")

    def find(self, agent_id: str) -> AgentSpec | None:
        for a in self.agents:
            if a.id == agent_id:
                return a
        return None
