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
MAX_SPEAK_PER_MEMBER = 2
MIN_TURNS_BEFORE_SUMMARIZE = 2
MAX_TURNS_BEFORE_SUMMARIZE = 8  # 接近 MAX_TURNS 时强制 summarize


# ──── 决策校验器（程序化硬规则）──────────────────────────────────────────


def validate_decision(
    action: str,
    agent_id: str,
    state: ChatState,
    member_ids: list[str],
) -> tuple[str, str]:
    """校验 host_router 的决策，不通过时强制修正。

    返回 (修正后的 action, 修正后的 agent_id)。
    """
    turn_count = state["turn_count"]
    speak_count = state.get("speak_count", {})
    last_agent = state.get("next_agent", "")
    search_failed = state.get("search_failed_count", 0) > 0

    # 规则 1：第一轮（寒暄），强制 ask_user
    if turn_count == 0 and action == "assign":
        return "ask_user", ""

    # 规则 2：turn_count < MIN → 拒绝 summarize，强制继续讨论
    if action == "summarize" and turn_count < MIN_TURNS_BEFORE_SUMMARIZE:
        # 找一个还没发过言或发言次数最少的成员
        available = [m for m in member_ids if speak_count.get(m, 0) < MAX_SPEAK_PER_MEMBER]
        if available:
            # 选发言次数最少的
            available.sort(key=lambda m: speak_count.get(m, 0))
            return "assign", available[0]
        return "ask_user", ""

    # 规则 3：接近上限时强制 summarize
    if turn_count >= MAX_TURNS_BEFORE_SUMMARIZE and action != "summarize":
        return "summarize", ""

    # 规则 4：成员发言次数上限
    if action == "assign" and speak_count.get(agent_id, 0) >= MAX_SPEAK_PER_MEMBER:
        available = [
            m
            for m in member_ids
            if speak_count.get(m, 0) < MAX_SPEAK_PER_MEMBER and m != last_agent
        ]
        if available:
            available.sort(key=lambda m: speak_count.get(m, 0))
            return "assign", available[0]
        # 所有成员都到上限了，强制 summarize
        return "summarize", ""

    # 规则 5：不允许连续同一成员
    if action == "assign" and agent_id == last_agent:
        available = [
            m for m in member_ids if m != agent_id and speak_count.get(m, 0) < MAX_SPEAK_PER_MEMBER
        ]
        if available:
            return "assign", available[0]
        return "summarize", ""

    # 规则 6：搜索已失败，拒绝再次搜索
    if action == "search" and search_failed:
        available = [m for m in member_ids if speak_count.get(m, 0) < MAX_SPEAK_PER_MEMBER]
        if available:
            available.sort(key=lambda m: speak_count.get(m, 0))
            return "assign", available[0]
        return "summarize", ""

    # 规则 7：搜索结果不允许交给刚发过言的同一成员（连续发言）
    if action == "search" and agent_id == last_agent:
        available = [
            m for m in member_ids if m != agent_id and speak_count.get(m, 0) < MAX_SPEAK_PER_MEMBER
        ]
        if available:
            available.sort(key=lambda m: speak_count.get(m, 0))
            return "search", available[0]  # 保持 search action，只换 target
        return "summarize", ""

    return action, agent_id


def _get_model(role: str, *, streaming: bool = True) -> Any:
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
        streaming=streaming,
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
1. 如果是打招呼、寒暄、或完全没有信息量的输入（如"你好"、"在吗"、"帮帮我"），用 ask_user 追问具体需求，**不要分配成员发言**
2. 如果用户问题太模糊（没有具体场景/目标/约束），先追问
3. 如果需要实时信息（新闻/数据/趋势），用搜索，把结果分配给最合适的成员消化
4. 每个成员最多发言 2 次，避免重复
5. 通常 2-4 轮成员发言后就可以让团长总结
6. 不要让同一个成员连续发言两次
7. 如果之前搜索失败了，不要再重试搜索"""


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
    agent_id = decision.get("agent", member_ids[0] if member_ids else "")

    # 程序化校验：LLM 的决策经过硬规则修正
    action, agent_id = validate_decision(action, agent_id, state, member_ids)

    if action == "assign":
        return {"next_agent": agent_id, "turn_count": state["turn_count"] + 1}

    elif action == "search":
        query = decision.get("query", "")
        if not query:
            return {"next_agent": "__summarize__", "turn_count": state["turn_count"] + 1}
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

    # 更新发言计数（供 validate_decision 使用）
    speak_count = dict(state.get("speak_count", {}))
    speak_count[agent_id] = speak_count.get(agent_id, 0) + 1

    return {
        "messages": [AIMessage(content=response.content, name=agent.name)],
        "speak_count": speak_count,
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
        # 搜索失败：记录失败标记，next_agent 设为 __retry__ 让 host_router 重新决策
        return {
            "messages": [
                AIMessage(
                    content="（搜索服务暂不可用，请基于已有信息回答）",
                    name="系统",
                )
            ],
            "search_failed_count": state.get("search_failed_count", 0) + 1,
            "next_agent": "__retry__",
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
    # 不加 turn_count：host_router 统一计数，search_node 只是中间路由节点
    return {
        "messages": [
            AIMessage(
                content=f"我搜索了「{query}」，请相关成员消化以下搜索结果。", name=ctx.host.name
            ),
            tool_message,
        ],
        "next_agent": target_agent_id,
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

    # 第一步：critique（streaming=False 避免 on_chat_model_stream 把 JSON 混入 summary_buffer）
    critique_prompt = LEADER_CRITIQUE_SYSTEM.format(
        leader_name=leader.name, leader_persona=leader.persona
    )
    critique_model = _get_model("leader", streaming=False)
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
    if next_agent == "__retry__":
        return "host_router"
    return "member_speak"
