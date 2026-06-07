"""LangGraph StateGraph 定义：群聊编排核心。"""

import json
from typing import Annotated, Any

from langchain_core.messages import AIMessage, BaseMessage, SystemMessage
from langchain_openai import ChatOpenAI
from langgraph.graph import END, StateGraph
from langgraph.graph.message import add_messages
from typing_extensions import TypedDict

from app.chat.engine import SQUAD_CONFIG
from app.core.config import settings

MAX_TURNS = 10


class ChatState(TypedDict):
    messages: Annotated[list[BaseMessage], add_messages]
    next_agent: str
    turn_count: int


class SSEEvent:
    def __init__(self, event: str, data: dict[str, Any]):
        self.event = event
        self.data = data


def _get_model(role: str) -> ChatOpenAI:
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


def _get_agent_config(agent_id: str) -> dict[str, Any]:
    for agent in SQUAD_CONFIG["agents"]:
        if agent["id"] == agent_id:
            return dict(agent)
    raise ValueError(f"Unknown agent: {agent_id}")


def _build_member_ids() -> list[str]:
    return [a["id"] for a in SQUAD_CONFIG["agents"] if a["role"] == "member"]


HOST_ROUTER_SYSTEM = """你是群聊讨论的主持人。根据当前对话上下文，输出一个 JSON 决策。

可用成员：{members}

输出格式（严格 JSON，不要其他内容）：
- 分配成员发言：{{"action": "assign", "agent": "<成员id>"}}
- 让团长总结：{{"action": "summarize"}}
- 追问用户：{{"action": "ask_user", "question": "<追问内容>"}}

决策原则：
1. 如果用户问题太模糊，先追问
2. 每个成员最多发言 2 次，避免重复
3. 通常 2-4 轮成员发言后就可以让团长总结
4. 不要让同一个成员连续发言两次"""


async def host_router(state: ChatState) -> dict[str, Any]:
    members = _build_member_ids()
    system_prompt = HOST_ROUTER_SYSTEM.format(members=", ".join(members))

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
        agent_id = decision.get("agent", members[0])
        if agent_id not in members:
            agent_id = members[0]
        return {"next_agent": agent_id, "turn_count": state["turn_count"] + 1}
    elif action == "ask_user":
        question = decision.get("question", "能再详细说说吗？")
        return {
            "messages": [AIMessage(content=question, name="主持人")],
            "next_agent": "__ask_user__",
            "turn_count": state["turn_count"] + 1,
        }
    else:
        return {"next_agent": "__summarize__", "turn_count": state["turn_count"] + 1}


async def member_speak(state: ChatState) -> dict[str, Any]:
    agent_id = state["next_agent"]
    agent_config = _get_agent_config(agent_id)

    system_prompt = (
        f"你是「{agent_config['name']}」。{agent_config['persona']}\n\n"
        "请基于前面的对话上下文发表你的观点。可以引用或回应其他成员的发言。"
    )

    model = _get_model("member")
    messages: list[BaseMessage] = [SystemMessage(content=system_prompt)] + state["messages"]

    response = await model.ainvoke(messages)

    return {
        "messages": [AIMessage(content=response.content, name=agent_config["name"])],
    }


async def leader_summarize(state: ChatState) -> dict[str, Any]:
    leader_config = _get_agent_config("leader")

    system_prompt = (
        f"你是「{leader_config['name']}」。{leader_config['persona']}\n\n"
        "现在讨论已经结束，请对以上所有成员的发言进行反思和总结。"
    )

    model = _get_model("leader")
    messages: list[BaseMessage] = [SystemMessage(content=system_prompt)] + state["messages"]

    response = await model.ainvoke(messages)

    return {
        "messages": [AIMessage(content=response.content, name=leader_config["name"])],
    }


def _should_continue(state: ChatState) -> str:
    if state["turn_count"] >= MAX_TURNS:
        return "leader_summarize"
    next_agent = state.get("next_agent", "__summarize__")
    if next_agent == "__summarize__":
        return "leader_summarize"
    if next_agent == "__ask_user__":
        return END
    return "member_speak"


def build_graph() -> StateGraph:  # type: ignore[type-arg]
    graph: StateGraph = StateGraph(ChatState)  # type: ignore[type-arg]

    graph.add_node("host_router", host_router)
    graph.add_node("member_speak", member_speak)
    graph.add_node("leader_summarize", leader_summarize)

    graph.set_entry_point("host_router")

    graph.add_conditional_edges(
        "host_router",
        _should_continue,
        {
            "member_speak": "member_speak",
            "leader_summarize": "leader_summarize",
            END: END,
        },
    )

    graph.add_edge("member_speak", "host_router")
    graph.add_edge("leader_summarize", END)

    return graph


def compile_graph(checkpointer=None):  # type: ignore[no-untyped-def]
    graph = build_graph()
    return graph.compile(checkpointer=checkpointer)
