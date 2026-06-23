"""LangGraph StateGraph 定义：编排结构。

只保留 StateGraph 建图、路由判断、编译入口。
所有节点函数统一在 nodes.py。
ChatState 定义在 __init__.py 避免循环导入。
"""

from langgraph.graph import END, StateGraph

from app.chat.engine import ChatState
from app.chat.engine.nodes import (
    host_router,
    leader_summarize,
    member_speak,
    search_node,
    should_continue,
)


def build_graph() -> StateGraph:  # type: ignore[type-arg]
    graph: StateGraph = StateGraph(ChatState)  # type: ignore[type-arg]

    graph.add_node("host_router", host_router)
    graph.add_node("member_speak", member_speak)
    graph.add_node("search_node", search_node)
    graph.add_node("leader_summarize", leader_summarize)

    graph.set_entry_point("host_router")

    graph.add_conditional_edges(
        "host_router",
        should_continue,
        {
            "member_speak": "member_speak",
            "search_node": "search_node",
            "leader_summarize": "leader_summarize",
            "host_router": "host_router",
            END: END,
        },
    )

    graph.add_edge("member_speak", "host_router")
    graph.add_edge("search_node", "member_speak")
    graph.add_edge("leader_summarize", END)

    return graph


def compile_graph(checkpointer=None):  # type: ignore[no-untyped-def]
    graph = build_graph()
    return graph.compile(checkpointer=checkpointer)
