"""LangGraph 节点函数：host_router / member_speak / search_node / leader_summarize。

所有节点函数统一在此文件，graph.py 只保留 build_graph() 编排结构。
"""

import json
from typing import Any

from langchain_core.messages import AIMessage, BaseMessage, SystemMessage, ToolMessage
from langgraph.graph import END

from app.chat.engine import AgentSpec, ChatState
from app.chat.engine.tools import format_search_results, tavily_search
from app.core.config import settings
from app.core.exceptions import UpstreamError

MAX_TURNS = 10


def _get_model(role: str) -> Any:
    from langchain_openai import ChatOpenAI

    model_name = {
        "host": settings.host_model,
        "member": settings.member_model,
        "leader": settings.leader_model,
    }[role]
    return ChatOpenAI(
        model=model_name,
        base_url=settings.model_gateway_base_url,
        api_key=settings.model_gateway_api_key,  # type: ignore[arg-type]
        streaming=True,
    )


# ──── host_router ──────────────────────────────────────────────────────────

HOST_ROUTER_SYSTEM = """你是群聊讨论的主持人。根据当前对话上下文，输出一个 JSON 决策。

可用成员：{members}

输出格式（严格 JSON，不要其他内容）：
- 分配成员发言：{{"action": "assign", "agent": "<成员id>"}}
- 搜索信息：{{"action": "search", "query": "搜索关键词", "agent": "<谁来消化结果>"}}
- 让团长总结：{{"action": "summarize"}}
- 追问用户：{{"action": "ask_user", "question": "<追问内容>"}}

决策原则：
1. 如果用户问题太模糊，先追问
2. 如果需要实时信息（新闻/数据/趋势），用搜索，把结果分配给最合适的成员消化
3. 每个成员最多发言 2 次，避免重复
4. 通常 2-4 轮成员发言后就可以让团长总结
5. 不要让同一个成员连续发言两次
6. 如果之前搜索失败了，不要再重试搜索"""


async def host_router(state: ChatState) -> dict[str, Any]:
    ctx = state["squad_context"]
    member_ids = [m.id for m in ctx.members]
    if not member_ids:
        return {"next_agent": "__summarize__", "turn_count": state["turn_count"] + 1}

    system_prompt = HOST_ROUTER_SYSTEM.format(members=", ".join(member_ids))

    model = _get_model("host")
    messages: list[BaseMessage] = [SystemMessage(content=system_prompt)] + state["messages"]

    response = await model.ainvoke(messages)
    content = str(response.content).strip()

    try:
        if "```" in content:
            content = content.split("```")[1]
            if content.startswith("json"):
                content = content[4:]
            content = content.strip()
        decision = json.loads(content)
    except (json.JSONDecodeError, IndexError):
        decision = {"action": "summarize"}

    action = decision.get("action", "summarize")

    if action == "assign":
        agent_id = decision.get("agent", member_ids[0])
        if agent_id not in member_ids:
            agent_id = member_ids[0]
        return {"next_agent": agent_id, "turn_count": state["turn_count"] + 1}

    elif action == "search":
        query = decision.get("query", "")
        agent_id = decision.get("agent", member_ids[0] if member_ids else "")
        if not query or agent_id not in member_ids:
            # 搜索条件不完整，直接让团长总结
            return {"next_agent": "__summarize__", "turn_count": state["turn_count"] + 1}
        host_name = ctx.host.name if ctx.agents else "主持人"
        return {
            "next_agent": "__search__",
            "search_query": query,
            "search_target": agent_id,
            "turn_count": state["turn_count"] + 1,
        }

    elif action == "ask_user":
        question = decision.get("question", "能再详细说说吗？")
        host_name = ctx.host.name if ctx.agents else "主持人"
        return {
            "messages": [AIMessage(content=question, name=host_name)],
            "next_agent": "__ask_user__",
            "turn_count": state["turn_count"] + 1,
        }
    else:
        return {"next_agent": "__summarize__", "turn_count": state["turn_count"] + 1}


# ──── member_speak ─────────────────────────────────────────────────────────


async def member_speak(state: ChatState) -> dict[str, Any]:
    ctx = state["squad_context"]
    agent_id = state["next_agent"]
    agent: AgentSpec | None = ctx.find(agent_id)
    if agent is None:
        return {"messages": []}

    system_prompt = (
        f"你是「{agent.name}」。{agent.persona}\n\n"
        "请基于前面的对话上下文发表你的观点。可以引用或回应其他成员的发言。"
    )

    model = _get_model("member")
    messages: list[BaseMessage] = [SystemMessage(content=system_prompt)] + state["messages"]

    response = await model.ainvoke(messages)

    return {
        "messages": [AIMessage(content=response.content, name=agent.name)],
    }


# ──── search_node ──────────────────────────────────────────────────────────


async def search_node(state: ChatState) -> dict[str, Any]:
    """执行联网搜索，把结果注入 ToolMessage，后续让目标成员消化。"""
    query = state.get("search_query", "")
    target_agent_id = state.get("search_target", "")
    ctx = state["squad_context"]

    # emit tool_call SSE（通过 messages 追加标记）
    # 实际 SSE 事件由 router 监听 on_tool_start/on_tool_end 发出

    try:
        results = await tavily_search(query, max_results=5)
        search_summary = format_search_results(results)
    except UpstreamError:
        # 搜索失败：记录一次失败标记，主持人下次不要再选搜索
        return {
            "messages": [
                AIMessage(
                    content="（搜索服务暂不可用，请基于已有信息回答）",
                    name="系统",
                )
            ],
            "search_failed_count": state.get("search_failed_count", 0) + 1,
        }

    # 把搜索结果作为 ToolMessage 注入消息历史
    # tool_call_id 必填（LangGraph 要求），这里用 query 哈希作为 id
    import hashlib

    tool_call_id = hashlib.sha256(query.encode()).hexdigest()[:16]
    tool_message = ToolMessage(
        content=f"关于「{query}」的搜索结果：\n\n{search_summary}",
        tool_call_id=tool_call_id,
        name="搜索工具",
    )

    # 把搜索目标 agent_id 写回 state，让 _should_continue 路由到正确的 member
    return {
        "messages": [
            AIMessage(
                content=f"我搜索了「{query}」，请相关成员消化以下搜索结果。", name=ctx.host.name
            ),
            tool_message,
        ],
        "next_agent": target_agent_id,
        "turn_count": state["turn_count"] + 1,
    }


# ──── leader_summarize（含团长反思两步法）─────────────────────────────────

LEADER_CRITIQUE_SYSTEM = """你是「{leader_name}」（{leader_persona}）。

在总结之前，先审视所有成员的发言，找出矛盾点和重复点。
输出格式（JSON）：
{{"contradictions": ["矛盾点1", ...], "redundancies": ["重复点1", ...], "gaps": ["遗漏1", ...]}}"""


LEADER_SUMMARY_SYSTEM = """你是「{leader_name}」（{leader_persona}）。

现在讨论已经结束。你之前已经找出的质疑要点是：
{critique}

请综合所有成员的发言和你的质疑要点，输出一个结构化的总结（markdown 格式，含标题和要点列表）。
总结要简洁、可操作，不超过 200 字。"""


async def leader_summarize(state: ChatState) -> dict[str, Any]:
    """团长反思：先 critique（质疑），再基于 critique 输出总结。"""
    ctx = state["squad_context"]
    leader = ctx.leader

    # 第一步：critique
    critique_prompt = LEADER_CRITIQUE_SYSTEM.format(
        leader_name=leader.name, leader_persona=leader.persona
    )
    critique_model = _get_model("leader")
    critique_messages: list[BaseMessage] = [SystemMessage(content=critique_prompt)] + state[
        "messages"
    ]

    critique_response = await critique_model.ainvoke(critique_messages)
    critique_text = str(critique_response.content)

    # 解析 critique JSON（失败就用原始文本）
    try:
        if "```" in critique_text:
            critique_text = critique_text.split("```")[1]
            if critique_text.startswith("json"):
                critique_text = critique_text[4:]
            critique_text = critique_text.strip()
        critique_obj = json.loads(critique_text)
        critique_summary = json.dumps(critique_obj, ensure_ascii=False, indent=2)
    except (json.JSONDecodeError, IndexError):
        critique_summary = critique_text

    # 第二步：summary（带 critique 上下文）
    summary_prompt = LEADER_SUMMARY_SYSTEM.format(
        leader_name=leader.name,
        leader_persona=leader.persona,
        critique=critique_summary,
    )
    summary_model = _get_model("leader")
    summary_messages: list[BaseMessage] = [SystemMessage(content=summary_prompt)] + state[
        "messages"
    ]

    summary_response = await summary_model.ainvoke(summary_messages)

    return {
        "messages": [AIMessage(content=summary_response.content, name=leader.name)],
        "leader_critique": critique_summary,
    }


# ──── 路由判断 ─────────────────────────────────────────────────────────────


def should_continue(state: ChatState) -> str:
    if state["turn_count"] >= MAX_TURNS:
        return "leader_summarize"
    next_agent = state.get("next_agent", "__summarize__")
    if next_agent == "__summarize__":
        return "leader_summarize"
    if next_agent == "__ask_user__":
        return END
    if next_agent == "__search__":
        return "search_node"
    return "member_speak"
