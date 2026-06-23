"""群聊 SSE 流式推送接口。

设计要点：
- 鉴权 + squad 校验 + session 校验**走标准 Depends + service**，失败抛
  CohorsException 走全局 handler 返回 JSON 标准格式
- 真正建立 SSE 流之前所有校验都过了
- SSE 流内部异常通过 error 事件下发，不影响已发出的 200 OK
"""

import asyncio
import json
import logging
from collections.abc import AsyncGenerator
from typing import Any

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import StreamingResponse
from langchain_core.messages import HumanMessage
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.models import User
from app.chat import service as chat_service
from app.chat.engine import ChatState, SquadContext
from app.chat.engine.graph import compile_graph
from app.chat.schemas import ChatRequest, MessageOut, SessionOut
from app.core.deps import get_current_user, get_db
from app.core.responses import success_response
from app.squad import service as squad_service

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/chat", tags=["chat"])


def _sse(event: str, data: dict[str, Any]) -> str:
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


async def _stream_chat(
    user_message: str,
    session_id: str,
    ctx: SquadContext,
) -> AsyncGenerator[str, None]:
    try:
        await chat_service.save_user_message(session_id, user_message)
    except Exception:
        yield _sse("error", {"code": "INTERNAL_ERROR", "message": "服务器开小差了，请稍后重试"})
        return

    queue: asyncio.Queue[str | None] = asyncio.Queue()
    messages_to_save: list[dict[str, Any]] = []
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
            "search_query": "",
            "search_target": "",
            "search_failed_count": 0,
            "leader_critique": "",
            "speak_count": {},
        }
        config = {"configurable": {"thread_id": session_id}}

        last_node = ""
        last_agent_id = ""
        summary_buffer = ""
        current_content_buffer = ""
        current_search_query = ""
        current_search_failed_count = 0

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
                    # 追踪搜索相关状态（供 search_node SSE 事件使用）
                    if output.get("search_query"):
                        current_search_query = output["search_query"]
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

                elif kind == "on_chain_end" and event.get("name") == "search_node":
                    output = event.get("data", {}).get("output", {})
                    search_failed_count = output.get(
                        "search_failed_count", current_search_failed_count
                    )
                    search_failed = search_failed_count > current_search_failed_count
                    target_agent_id = output.get("search_target", "")
                    target_agent = ctx.find(target_agent_id)

                    if search_failed:
                        await queue.put(
                            _sse(
                                "tool_call",
                                {
                                    "agentId": ctx.host.id,
                                    "toolName": "web_search",
                                    "toolInput": {"query": current_search_query},
                                },
                            )
                        )
                        await queue.put(
                            _sse(
                                "tool_result",
                                {
                                    "agentId": ctx.host.id,
                                    "toolName": "web_search",
                                    "toolOutput": "搜索服务暂不可用",
                                },
                            )
                        )
                    else:
                        # 搜索成功：发 tool_call + tool_result + agent_switch
                        await queue.put(
                            _sse(
                                "tool_call",
                                {
                                    "agentId": ctx.host.id,
                                    "toolName": "web_search",
                                    "toolInput": {"query": current_search_query},
                                },
                            )
                        )
                        await queue.put(
                            _sse(
                                "tool_result",
                                {
                                    "agentId": ctx.host.id,
                                    "toolName": "web_search",
                                    "toolOutput": "搜索完成",
                                },
                            )
                        )
                        if target_agent:
                            last_agent_id = target_agent_id
                            current_content_buffer = ""
                            await queue.put(
                                _sse(
                                    "agent_switch",
                                    {
                                        "agentId": target_agent_id,
                                        "agentName": target_agent.name,
                                        "agentRole": target_agent.role,
                                    },
                                )
                            )

        except Exception:
            await queue.put(
                _sse("error", {"code": "INTERNAL_ERROR", "message": "服务器开小差了，请稍后重试"})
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

    try:
        await chat_service.save_agent_messages(session_id, messages_to_save)
    except Exception:
        # 不静默吞掉：记录日志，但不阻塞 done 事件（用户已看到完整对话）
        logger.warning(
            "agent 消息持久化失败，session_id=%s, count=%d",
            session_id,
            len(messages_to_save),
            exc_info=True,
        )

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
    squad, agents = await squad_service.get_squad_with_agents(
        db, squad_id=body.squad_id, user_id=current_user.id
    )

    session = await chat_service.resolve_session(
        db, user=current_user, squad_id=squad.id, session_id=body.session_id
    )

    ctx = chat_service.build_squad_context(squad.id, squad.name, agents)

    return StreamingResponse(
        _stream_chat(body.message, session.id, ctx),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        },
    )


@router.get(
    "/sessions",
    summary="获取会话列表",
    description="返回当前用户的会话列表，cursor 分页，按更新时间倒序。",
)
async def list_sessions(
    request: Request,
    cursor: str | None = Query(default=None, description="上次响应的 nextCursor"),
    limit: int = Query(default=20, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    items, next_cursor, has_more = await chat_service.list_sessions(
        db, user_id=current_user.id, cursor=cursor, limit=limit
    )
    return success_response(
        request,
        {
            "items": [
                SessionOut.model_validate(s).model_dump(by_alias=True, mode="json") for s in items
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
    "/sessions/{session_id}/messages",
    summary="获取会话消息列表",
    description="返回指定会话的消息列表，cursor 分页，按 seq 正序。",
    responses={403: {"description": "无权访问该会话"}, 404: {"description": "会话不存在"}},
)
async def list_messages(
    session_id: str,
    request: Request,
    cursor: str | None = Query(default=None, description="上次响应的 nextCursor"),
    limit: int = Query(default=20, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    items, next_cursor, has_more = await chat_service.list_messages(
        db, session_id=session_id, user_id=current_user.id, cursor=cursor, limit=limit
    )
    return success_response(
        request,
        {
            "items": [
                MessageOut(
                    id=m.id,
                    session_id=m.session_id,
                    seq=m.seq,
                    role=m.role,
                    agent_config_id=m.agent_config_id,
                    content=m.content_encrypted,
                    message_type=m.message_type,
                    created_at=m.created_at,
                ).model_dump(by_alias=True, mode="json")
                for m in items
            ],
            "pagination": {
                "nextCursor": next_cursor,
                "prevCursor": None,
                "hasMore": has_more,
                "limit": limit,
            },
        },
    )


@router.delete(
    "/sessions/{session_id}",
    summary="删除会话",
    description="逻辑删除会话（设置 deleted_at），立即不可见。",
    responses={403: {"description": "无权删除该会话"}, 404: {"description": "会话不存在"}},
)
async def delete_session(
    session_id: str,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    await chat_service.delete_session(db, session_id=session_id, user_id=current_user.id)
    return success_response(request, None)
