"""联网搜索节点集成测试：Tavily 搜索 + 搜索失败 + 主持人路由到搜索。

目标：验证节点函数逻辑（host_router 能路由到 search_node、搜索超时降级等）。
不测 SSE 流（这由 router 层的 astream_events 事件循环保证，已有 test_chat.py 覆盖）。
LLM 调用通过 monkeypatch _get_model 替换为 fake。
"""

import json
from typing import Any

import pytest
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, SystemMessage

pytestmark = pytest.mark.integration


def _agents() -> list[dict[str, Any]]:
    return [
        {"role": "host", "name": "主持人", "persona": "协调"},
        {"role": "member", "name": "数据分析师", "persona": "擅长数据分析"},
        {"role": "leader", "name": "团长", "persona": "总结"},
    ]


def _ctx() -> Any:
    from app.chat.engine import AgentSpec, SquadContext

    return SquadContext(
        squad_id="test",
        name="测试",
        agents=tuple(
            AgentSpec(id=a["name"], role=a["role"], name=a["name"], persona=a["persona"])
            for a in _agents()
        ),
    )


# ──── host_router 直接测 ────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_host_router_returns_search(monkeypatch: pytest.MonkeyPatch) -> None:
    """主持人看到"趋势"关键词 → 返回 search 动作。"""

    class _FakeModel:
        async def ainvoke(self, messages: list[BaseMessage], **_kwargs: Any) -> AIMessage:  # type: ignore[type-arg]
            return AIMessage(
                content='{"action": "search", "query": "小红书爆款趋势", "agent": "数据分析师"}'
            )

    def _get(role: str, **kwargs) -> _FakeModel:  # noqa: ARG001
        return _FakeModel()

    monkeypatch.setattr("app.chat.engine.nodes._get_model", _get)

    from app.chat.engine.nodes import host_router

    state: dict[str, Any] = {
        "messages": [HumanMessage(content="最近小红书有什么爆款趋势")],
        "next_agent": "",
        "turn_count": 0,
        "squad_context": _ctx(),
        "search_query": "",
        "search_target": "",
        "search_failed_count": 0,
        "leader_critique": "",
    }

    result = await host_router(state)
    assert result["next_agent"] == "__search__", f"应该路由到搜索：{result}"
    assert result["search_query"] == "小红书爆款趋势"
    assert result["search_target"] == "数据分析师"


# ──── search_node 直接测 ────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_search_node_returns_tool_message(monkeypatch: pytest.MonkeyPatch) -> None:
    """search_node 成功搜索后返回 ToolMessage + agent_switch。"""
    from app.chat.engine import nodes

    async def _fake_search(query: str, max_results: int = 5) -> list[dict[str, str]]:
        return [{"title": f"结果1-{query}", "url": "https://example.com", "content": "相关内容"}]

    monkeypatch.setattr(nodes, "tavily_search", _fake_search)

    state: dict[str, Any] = {
        "messages": [HumanMessage(content="test")],
        "next_agent": "__search__",
        "turn_count": 2,
        "squad_context": _ctx(),
        "search_query": "小红书趋势",
        "search_target": "数据分析师",
        "search_failed_count": 0,
        "leader_critique": "",
    }

    result = await nodes.search_node(state)
    assert "messages" in result
    assert result["next_agent"] == "数据分析师", "search_node 应将 next_agent 设为搜索目标"
    # search_node 不加 turn_count（host_router 统一计数）
    assert "turn_count" not in result
    # messages 里应包含 ToolMessage
    tool_msgs = [m for m in result["messages"] if hasattr(m, "name") and m.name == "搜索工具"]
    assert len(tool_msgs) == 1, "应有一条 ToolMessage"
    assert "趋势" in tool_msgs[0].content


@pytest.mark.asyncio
async def test_search_node_upstream_failure(monkeypatch: pytest.MonkeyPatch) -> None:
    """搜索超时 → 返回 search_failed_count +1 + 不崩溃。"""
    from app.chat.engine import nodes
    from app.core.exceptions import UpstreamError

    async def _fail_search(*_a: Any, **_kw: Any) -> Any:
        raise UpstreamError(service="SEARCH")

    monkeypatch.setattr(nodes, "tavily_search", _fail_search)

    state: dict[str, Any] = {
        "messages": [HumanMessage(content="test")],
        "next_agent": "__search__",
        "turn_count": 2,
        "squad_context": _ctx(),
        "search_query": "test",
        "search_target": "数据分析师",
        "search_failed_count": 0,
        "leader_critique": "",
    }

    result = await nodes.search_node(state)
    assert "messages" in result
    assert result["search_failed_count"] == 1
    # 搜索失败时 next_agent 设为 __retry__，让 host_router 重新决策
    assert result.get("next_agent") == "__retry__"


# ──── leader_summarize 两步法测 ──────────────────────────────────────────────


@pytest.mark.asyncio
async def test_leader_two_step(monkeypatch: pytest.MonkeyPatch) -> None:
    """leader_summarize 先输出 critique（矛盾/重复/遗漏），再输出 summary。"""
    from app.chat.engine import nodes

    call_count = 0

    class _FakeCritiqueModel:
        async def ainvoke(self, messages: list[BaseMessage], **_kwargs: Any) -> AIMessage:  # type: ignore[type-arg]
            return AIMessage(
                content=json.dumps(
                    {
                        "contradictions": ["A说增长，B说下降"],
                        "redundancies": ["C和D都提到了数据"],
                        "gaps": ["没有人提到时间范围"],
                    }
                )
            )

    class _FakeSummaryModel:
        async def ainvoke(self, messages: list[BaseMessage], **_kwargs: Any) -> AIMessage:  # type: ignore[type-arg]
            return AIMessage(content="## 总结\n核心观点：数据有分歧，需进一步验证。")

    def _get_model(role: str, **kwargs) -> Any:  # noqa: ARG001
        nonlocal call_count
        call_count += 1
        return _FakeCritiqueModel() if call_count <= 1 else _FakeSummaryModel()

    monkeypatch.setattr(nodes, "_get_model", _get_model)

    state: dict[str, Any] = {
        "messages": [
            SystemMessage(content="讨论：选题方向"),
            AIMessage(content="数据在增长", name="数据分析师"),
            AIMessage(content="我不同意，数据在下降", name="数据分析师"),
        ],
        "next_agent": "__summarize__",
        "turn_count": 3,
        "squad_context": _ctx(),
        "search_query": "",
        "search_target": "",
        "search_failed_count": 0,
        "leader_critique": "",
    }

    result = await nodes.leader_summarize(state)
    assert "leader_critique" in result, "应返回 leader_critique"
    assert "contradictions" in result["leader_critique"], "critique 应包含矛盾"
    assert "messages" in result
    assert "总结" in result["messages"][0].content, "summary 应包含结构化标题"
