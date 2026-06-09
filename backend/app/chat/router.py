"""群聊 SSE 流式推送接口。

设计要点：
- 鉴权 + squad 校验 + session 校验**走标准 Depends + service**，失败抛
  CohorsException 走全局 handler 返回 JSON 标准格式
- 真正建立 SSE 流之前所有校验都过了
- SSE 流内部异常通过 error 事件下发，不影响已发出的 200 OK
"""

import asyncio
import json
from collections.abc import AsyncGenerator
from typing import Any

from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse
from langchain_core.messages import HumanMessage
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.models import User
from app.chat.engine import AgentSpec, SquadContext
from app.chat.engine.graph import ChatState, compile_graph
from app.chat.models import Message, Session
from app.core.deps import get_current_user, get_db
from app.core.exceptions import ConflictError, NotFound, PermissionDenied
from app.db.session import AsyncSessionFactory
from app.squad import service as squad_service
from app.squad.models import AgentConfig

router = APIRouter(prefix="/chat", tags=["chat"])


class ChatRequest(BaseModel):
    squad_id: str = Field(..., description="智囊团 ID")
    message: str = Field(..., min_length=1, description="用户消息")
    session_id: str | None = Field(default=None, description="会话 ID，不传则创建新会话")


def _sse(event: str, data: dict[str, Any]) -> str:
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


def _build_squad_context(squad_id: str, squad_name: str, agents: list[AgentConfig]) -> SquadContext:
    return SquadContext(
        squad_id=squad_id,
        name=squad_name,
        agents=tuple(
            AgentSpec(id=a.id, role=a.role, name=a.name, persona=a.persona) for a in agents
        ),
    )


async def _resolve_session(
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
        # 显式提交：StreamingResponse 返回后 get_db 才会 commit，但 _stream_chat
        # 已经开始往 messages 写了；session 必须先落库才能引用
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


async def _save_user_message(session_id: str, content: str) -> None:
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


async def _save_agent_messages(session_id: str, messages_to_save: list[dict[str, Any]]) -> None:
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


async def _stream_chat(
    user_message: str,
    session_id: str,
    ctx: SquadContext,
) -> AsyncGenerator[str, None]:
    try:
        await _save_user_message(session_id, user_message)
    except Exception as e:
        yield _sse("error", {"code": "INTERNAL_ERROR", "message": f"保存消息失败: {e!r}"})
        return

    queue: asyncio.Queue[str | None] = asyncio.Queue()
    messages_to_save: list[dict[str, Any]] = []

    # 把 agent_id → agent_config_id 的映射准备好（持久化用）
    agent_to_config_id = {a.id: a.id for a in ctx.agents}

    async def _run_graph() -> None:
        from app.main import app as _app

        checkpointer = getattr(_app.state, "checkpointer", None)
        graph = compile_graph(checkpointer=checkpointer)  # type: ignore[no-untyped-call]
        initial_state: ChatState = {
            "messages": [HumanMessage(content=user_message)],
            "next_agent": "",
            "turn_count": 0,
            "squad_context": ctx,
        }
        config = {"configurable": {"thread_id": session_id}}

        last_node = ""
        last_agent_id = ""
        summary_buffer = ""
        current_content_buffer = ""

        try:
            async for event in graph.astream_events(initial_state, config=config, version="v2"):
                kind = event["event"]
                metadata = event.get("metadata", {})
                node = metadata.get("langgraph_node", "")

                if kind == "on_chat_model_stream":
                    chunk = event["data"]["chunk"]
                    if not hasattr(chunk, "content") or not chunk.content:
                        continue
                    if node == "host_router":
                        continue
                    if node == "member_speak":
                        current_content_buffer += chunk.content
                        await queue.put(
                            _sse(
                                "token",
                                {"agentId": last_agent_id or "member", "content": chunk.content},
                            )
                        )
                        last_node = node
                    elif node == "leader_summarize":
                        if last_node != "leader_summarize":
                            last_node = "leader_summarize"
                            last_agent_id = ctx.leader.id
                            await queue.put(
                                _sse(
                                    "agent_switch",
                                    {
                                        "agentId": ctx.leader.id,
                                        "agentName": ctx.leader.name,
                                        "agentRole": ctx.leader.role,
                                    },
                                )
                            )
                        summary_buffer += chunk.content
                        await queue.put(
                            _sse("token", {"agentId": ctx.leader.id, "content": chunk.content})
                        )

                elif kind == "on_chain_end" and event.get("name") == "host_router":
                    output = event.get("data", {}).get("output", {})
                    next_agent = output.get("next_agent", "")
                    if next_agent == "__ask_user__":
                        msgs = output.get("messages", [])
                        if msgs:
                            ask_content = (
                                msgs[0].content if hasattr(msgs[0], "content") else str(msgs[0])
                            )
                            await queue.put(
                                _sse(
                                    "agent_switch",
                                    {
                                        "agentId": ctx.host.id,
                                        "agentName": ctx.host.name,
                                        "agentRole": "host",
                                    },
                                )
                            )
                            await queue.put(
                                _sse("token", {"agentId": ctx.host.id, "content": ask_content})
                            )
                            await queue.put(
                                _sse("agent_done", {"agentId": ctx.host.id, "messageId": ""})
                            )
                            messages_to_save.append(
                                {
                                    "content": ask_content,
                                    "message_type": "text",
                                    "agent_config_id": agent_to_config_id.get(ctx.host.id),
                                }
                            )
                    elif next_agent and not next_agent.startswith("__"):
                        last_agent_id = next_agent
                        current_content_buffer = ""
                        agent = ctx.find(next_agent)
                        if agent:
                            await queue.put(
                                _sse(
                                    "agent_switch",
                                    {
                                        "agentId": next_agent,
                                        "agentName": agent.name,
                                        "agentRole": agent.role,
                                    },
                                )
                            )

                elif kind == "on_chain_end" and event.get("name") == "member_speak":
                    if current_content_buffer:
                        messages_to_save.append(
                            {
                                "content": current_content_buffer,
                                "message_type": "text",
                                "agent_config_id": agent_to_config_id.get(last_agent_id),
                            }
                        )
                        current_content_buffer = ""
                    await queue.put(_sse("agent_done", {"agentId": last_agent_id, "messageId": ""}))

                elif kind == "on_chain_end" and event.get("name") == "leader_summarize":
                    if summary_buffer:
                        messages_to_save.append(
                            {
                                "content": summary_buffer,
                                "message_type": "summary",
                                "agent_config_id": agent_to_config_id.get(ctx.leader.id),
                            }
                        )
                    await queue.put(
                        _sse(
                            "chairman_summary", {"summaryMarkdown": summary_buffer, "messageId": ""}
                        )
                    )
                    await queue.put(_sse("agent_done", {"agentId": ctx.leader.id, "messageId": ""}))

        except Exception as e:
            await queue.put(
                _sse("error", {"code": "INTERNAL_ERROR", "message": f"编排异常: {e!r}"})
            )
        finally:
            await queue.put(None)

    task = asyncio.create_task(_run_graph())

    while True:
        item = await queue.get()
        if item is None:
            break
        yield item

    await task

    import contextlib

    with contextlib.suppress(Exception):
        await _save_agent_messages(session_id, messages_to_save)

    yield _sse("done", {"sessionId": session_id, "totalTokens": 0})


@router.post(
    "/stream",
    summary="群聊流式推送",
    description=(
        "发送消息触发智囊团讨论。鉴权 / squad / session 校验失败返回标准 JSON 错误；"
        "校验通过后建立 SSE 流，SSE 流内部异常通过 error 事件下发。"
    ),
    responses={
        401: {"description": "未登录"},
        403: {"description": "无权访问该智囊团或会话"},
        404: {"description": "智囊团或会话不存在"},
        409: {"description": "会话与智囊团不匹配"},
    },
)
async def chat_stream(
    body: ChatRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> StreamingResponse:
    # 1. 校验 squad（存在 + 归属 + 软删）+ 加载 agents
    squad, agents = await squad_service.get_squad_with_agents(
        db, squad_id=body.squad_id, user_id=current_user.id
    )

    # 2. 校验 / 创建 session
    session = await _resolve_session(
        db, user=current_user, squad_id=squad.id, session_id=body.session_id
    )

    # 3. 构建 SquadContext（不可变，安全传入 graph）
    ctx = _build_squad_context(squad.id, squad.name, agents)

    return StreamingResponse(
        _stream_chat(body.message, session.id, ctx),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        },
    )
