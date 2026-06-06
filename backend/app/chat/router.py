"""群聊 SSE 流式推送接口。"""

import json
from collections.abc import AsyncGenerator
from typing import Any

from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse
from langchain_core.messages import HumanMessage
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.models import User
from app.chat.engine import SQUAD_CONFIG
from app.chat.engine.graph import ChatState, compile_graph
from app.core.deps import get_current_user, get_db

router = APIRouter(prefix="/chat", tags=["chat"])


class ChatRequest(BaseModel):
    squad_id: int = Field(default=1, description="智囊团 ID（暂时固定）")
    message: str = Field(..., min_length=1, description="用户消息")


def _sse(event: str, data: dict[str, Any]) -> str:
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


def _find_agent(agent_id: str) -> dict[str, Any] | None:
    for a in SQUAD_CONFIG["agents"]:
        if a["id"] == agent_id:
            return dict(a)
    return None


async def _stream_chat(user_message: str) -> AsyncGenerator[str, None]:
    graph = compile_graph()  # type: ignore[no-untyped-call]

    initial_state: ChatState = {
        "messages": [HumanMessage(content=user_message)],
        "next_agent": "",
        "turn_count": 0,
    }

    last_node = ""
    last_agent_id = ""
    summary_buffer = ""

    async for event in graph.astream_events(initial_state, version="v2"):
        kind = event["event"]
        metadata = event.get("metadata", {})
        node = metadata.get("langgraph_node", "")

        # 只处理 streaming token
        if kind == "on_chat_model_stream":
            chunk = event["data"]["chunk"]
            if not hasattr(chunk, "content") or not chunk.content:
                continue

            # 主持人不推送 token
            if node == "host_router":
                continue

            # 成员发言
            if node == "member_speak":
                if last_node != "member_speak" or last_agent_id == "":
                    # 新一轮 member_speak 开始，但此时我们不知道具体是哪个 agent
                    # 从 state 的 checkpoint 里无法直接获取
                    # 改用策略：跟踪 host_router 的输出来获取 next_agent
                    pass

                yield _sse(
                    "token", {"agentId": last_agent_id or "member", "content": chunk.content}
                )
                last_node = node

            # 团长总结
            elif node == "leader_summarize":
                if last_node != "leader_summarize":
                    last_node = "leader_summarize"
                    last_agent_id = "leader"
                    yield _sse(
                        "agent_switch",
                        {
                            "agentId": "leader",
                            "agentName": "团长",
                            "agentRole": "leader",
                        },
                    )
                summary_buffer += chunk.content
                yield _sse("token", {"agentId": "leader", "content": chunk.content})

        # 跟踪 host_router 的输出以获取 next_agent
        elif kind == "on_chain_end" and event.get("name") == "host_router":
            output = event.get("data", {}).get("output", {})
            next_agent = output.get("next_agent", "")
            if next_agent and not next_agent.startswith("__"):
                last_agent_id = next_agent
                agent_info = _find_agent(next_agent)
                if agent_info:
                    yield _sse(
                        "agent_switch",
                        {
                            "agentId": next_agent,
                            "agentName": agent_info["name"],
                            "agentRole": agent_info["role"],
                        },
                    )

        # 成员发言结束
        elif kind == "on_chain_end" and event.get("name") == "member_speak":
            yield _sse("agent_done", {"agentId": last_agent_id, "messageId": ""})

        # 团长总结结束
        elif kind == "on_chain_end" and event.get("name") == "leader_summarize":
            yield _sse(
                "chairman_summary",
                {
                    "summaryMarkdown": summary_buffer,
                    "messageId": "",
                },
            )
            yield _sse("agent_done", {"agentId": "leader", "messageId": ""})

    yield _sse("done", {"sessionId": "", "totalTokens": 0})


@router.post(
    "/stream",
    summary="群聊流式推送",
    description="发送消息触发智囊团讨论，SSE 流式返回各 agent 发言。",
)
async def chat_stream(
    body: ChatRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> StreamingResponse:
    return StreamingResponse(
        _stream_chat(body.message),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        },
    )
