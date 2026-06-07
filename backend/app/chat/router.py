"""群聊 SSE 流式推送接口。"""

import asyncio
import json
from collections.abc import AsyncGenerator
from typing import Any

from fastapi import APIRouter, Cookie
from fastapi.responses import StreamingResponse
from langchain_core.messages import HumanMessage
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.models import User
from app.chat.engine import SQUAD_CONFIG
from app.chat.engine.graph import ChatState, compile_graph
from app.chat.models import Message, Session
from app.db.session import AsyncSessionFactory

router = APIRouter(prefix="/chat", tags=["chat"])

HARDCODED_SQUAD_ID = "00000000-0000-0000-0000-000000000001"


class ChatRequest(BaseModel):
    squad_id: str = Field(default=HARDCODED_SQUAD_ID, description="智囊团 ID")
    message: str = Field(..., min_length=1, description="用户消息")
    session_id: str | None = Field(default=None, description="会话 ID，不传则创建新会话")


def _sse(event: str, data: dict[str, Any]) -> str:
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


def _find_agent(agent_id: str) -> dict[str, Any] | None:
    for a in SQUAD_CONFIG["agents"]:
        if a["id"] == agent_id:
            return dict(a)
    return None


async def _ensure_hardcoded_squad(db: AsyncSession) -> None:
    from app.squad.models import Squad

    existing = await db.get(Squad, HARDCODED_SQUAD_ID)
    if not existing:
        sys_user = await db.get(User, "00000000-0000-0000-0000-000000000000")
        if not sys_user:
            sys_user = User(
                id="00000000-0000-0000-0000-000000000000",
                email_encrypted="system@cohors.ai",
                email_hash="system",
                password_hash="",
                nickname="系统",
                is_active=False,
            )
            db.add(sys_user)
            await db.flush()
        squad = Squad(
            id=HARDCODED_SQUAD_ID,
            user_id="00000000-0000-0000-0000-000000000000",
            name="测试智囊团",
            is_preset=True,
        )
        db.add(squad)
        await db.flush()


async def _init_session(user: User, session_id: str | None, user_message: str) -> str:
    async with AsyncSessionFactory() as db:
        await _ensure_hardcoded_squad(db)
        if session_id is None:
            chat_session = Session(user_id=user.id, squad_id=HARDCODED_SQUAD_ID)
            db.add(chat_session)
            await db.flush()
            session_id = chat_session.id

        result = await db.scalar(
            select(func.coalesce(func.max(Message.seq), 0)).where(Message.session_id == session_id)
        )
        seq = (result or 0) + 1
        msg = Message(
            session_id=session_id,
            seq=seq,
            role="user",
            content_encrypted=user_message,
            message_type="text",
        )
        db.add(msg)
        await db.commit()
    return session_id


async def _save_agent_messages(session_id: str, messages_to_save: list[dict[str, Any]]) -> None:
    if not messages_to_save:
        return
    async with AsyncSessionFactory() as db:
        result = await db.scalar(
            select(func.coalesce(func.max(Message.seq), 0)).where(Message.session_id == session_id)
        )
        seq = (result or 0) + 1
        for m in messages_to_save:
            msg = Message(
                session_id=session_id,
                seq=seq,
                role="assistant",
                content_encrypted=m["content"],
                message_type=m["message_type"],
            )
            db.add(msg)
            seq += 1
        await db.commit()


async def _stream_chat(
    user_message: str, user: User, session_id: str | None
) -> AsyncGenerator[str, None]:
    try:
        session_id = await _init_session(user, session_id, user_message)
    except Exception as e:
        yield _sse("error", {"code": "INTERNAL_ERROR", "message": f"初始化失败: {e!r}"})
        return

    queue: asyncio.Queue[str | None] = asyncio.Queue()
    messages_to_save: list[dict[str, Any]] = []

    async def _run_graph() -> None:
        from starlette.requests import Request as _  # noqa: F401

        # 获取 checkpointer（应用启动时初始化的）
        from app.main import app as _app

        checkpointer = getattr(_app.state, "checkpointer", None)
        graph = compile_graph(checkpointer=checkpointer)  # type: ignore[no-untyped-call]
        initial_state: ChatState = {
            "messages": [HumanMessage(content=user_message)],
            "next_agent": "",
            "turn_count": 0,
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
                            last_agent_id = "leader"
                            await queue.put(
                                _sse(
                                    "agent_switch",
                                    {
                                        "agentId": "leader",
                                        "agentName": "团长",
                                        "agentRole": "leader",
                                    },
                                )
                            )
                        summary_buffer += chunk.content
                        await queue.put(
                            _sse("token", {"agentId": "leader", "content": chunk.content})
                        )

                elif kind == "on_chain_end" and event.get("name") == "host_router":
                    output = event.get("data", {}).get("output", {})
                    next_agent = output.get("next_agent", "")
                    if next_agent == "__ask_user__":
                        # 主持人追问用户
                        msgs = output.get("messages", [])
                        if msgs:
                            ask_content = (
                                msgs[0].content if hasattr(msgs[0], "content") else str(msgs[0])
                            )
                            await queue.put(
                                _sse(
                                    "agent_switch",
                                    {"agentId": "host", "agentName": "主持人", "agentRole": "host"},
                                )
                            )
                            await queue.put(
                                _sse("token", {"agentId": "host", "content": ask_content})
                            )
                            await queue.put(
                                _sse("agent_done", {"agentId": "host", "messageId": ""})
                            )
                            messages_to_save.append(
                                {"content": ask_content, "message_type": "text"}
                            )
                    elif next_agent and not next_agent.startswith("__"):
                        last_agent_id = next_agent
                        current_content_buffer = ""
                        agent_info = _find_agent(next_agent)
                        if agent_info:
                            await queue.put(
                                _sse(
                                    "agent_switch",
                                    {
                                        "agentId": next_agent,
                                        "agentName": agent_info["name"],
                                        "agentRole": agent_info["role"],
                                    },
                                )
                            )

                elif kind == "on_chain_end" and event.get("name") == "member_speak":
                    if current_content_buffer:
                        messages_to_save.append(
                            {"content": current_content_buffer, "message_type": "text"}
                        )
                        current_content_buffer = ""
                    await queue.put(_sse("agent_done", {"agentId": last_agent_id, "messageId": ""}))

                elif kind == "on_chain_end" and event.get("name") == "leader_summarize":
                    if summary_buffer:
                        messages_to_save.append(
                            {"content": summary_buffer, "message_type": "summary"}
                        )
                    await queue.put(
                        _sse(
                            "chairman_summary", {"summaryMarkdown": summary_buffer, "messageId": ""}
                        )
                    )
                    await queue.put(_sse("agent_done", {"agentId": "leader", "messageId": ""}))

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
    description="发送消息触发智囊团讨论，SSE 流式返回各 agent 发言。",
)
async def chat_stream(
    body: ChatRequest,
    cohors_session: str | None = Cookie(default=None),
) -> StreamingResponse:
    from app.auth.models import UserSession
    from app.core.security import hash_token

    if not cohors_session:
        return StreamingResponse(
            iter([_sse("error", {"code": "AUTH_TOKEN_INVALID", "message": "请先登录"})]),
            media_type="text/event-stream",
        )

    async with AsyncSessionFactory() as db:
        token_hash = hash_token(cohors_session)
        session_row = await db.scalar(
            select(UserSession).where(UserSession.token_hash == token_hash)
        )
        if not session_row:
            return StreamingResponse(
                iter([_sse("error", {"code": "AUTH_TOKEN_INVALID", "message": "登录凭证无效"})]),
                media_type="text/event-stream",
            )
        user = await db.get(User, session_row.user_id)
        if not user or not user.is_active:
            return StreamingResponse(
                iter([_sse("error", {"code": "AUTH_TOKEN_INVALID", "message": "用户无效"})]),
                media_type="text/event-stream",
            )

    return StreamingResponse(
        _stream_chat(body.message, user, body.session_id),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        },
    )
