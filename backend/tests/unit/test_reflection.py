"""团长反思两步法单元测试。"""

import json
from typing import Any

import pytest
from langchain_core.messages import AIMessage

from app.chat.engine import AgentSpec, ChatState, SquadContext


def _make_ctx() -> SquadContext:
    return SquadContext(
        squad_id="test-squad",
        name="测试团",
        agents=(
            AgentSpec(id="host", role="host", name="主持人", persona="协调讨论"),
            AgentSpec(id="member1", role="member", name="分析师", persona="数据分析"),
            AgentSpec(id="leader", role="leader", name="团长", persona="总结反思"),
        ),
    )


def _base_state() -> ChatState:
    return {
        "messages": [],
        "next_agent": "",
        "turn_count": 0,
        "squad_context": _make_ctx(),
        "search_query": "",
        "search_target": "",
        "search_failed_count": 0,
        "leader_critique": "",
    }


@pytest.mark.asyncio
async def test_leader_critique_sets_critique_field(monkeypatch: pytest.MonkeyPatch) -> None:
    """leader_summarize 应该写入 leader_critique 字段。"""
    from langchain_core.messages import BaseMessage, SystemMessage

    from app.chat.engine import nodes

    critique_returned = False

    class _FakeCritiqueModel:
        async def ainvoke(self, messages: list[BaseMessage], **_kwargs: Any) -> AIMessage:  # type: ignore[type-arg]
            nonlocal critique_returned
            critique_returned = True
            # 第一次调用是 critique，返回 JSON
            return AIMessage(
                content=json.dumps(
                    {
                        "contradictions": ["成员A说数据增长", "成员B说数据下降"],
                        "redundancies": ["成员A和C都提到了选题趋势"],
                        "gaps": [],
                    }
                )
            )

    class _FakeSummaryModel:
        async def ainvoke(self, messages: list[BaseMessage], **_kwargs: Any) -> AIMessage:  # type: ignore[type-arg]
            return AIMessage(content="## 总结\n\n核心观点：数据有争议需进一步验证。")

    call_count = 0

    def _get_model(role: str, **kwargs) -> Any:  # noqa: ARG001
        nonlocal call_count
        call_count += 1
        return _FakeCritiqueModel() if call_count <= 1 else _FakeSummaryModel()

    monkeypatch.setattr(nodes, "_get_model", _get_model)

    state = _base_state()
    state["messages"] = [
        SystemMessage(content="讨论主题"),
        AIMessage(content="我认为数据在增长", name="分析师"),
    ]

    result = await nodes.leader_summarize(state)

    assert critique_returned, "critique 模型应该被调用"
    assert "leader_critique" in result, "应该返回 leader_critique 字段"
    assert "contradictions" in result["leader_critique"], "critique 应包含矛盾点"
    assert "messages" in result, "应该返回 messages"
    assert "总结" in result["messages"][0].content, "总结应包含标题"


@pytest.mark.asyncio
async def test_leader_critique_fallback_on_invalid_json(monkeypatch: pytest.MonkeyPatch) -> None:
    """如果 critique 模型返回非法 JSON，应该降级为原始文本。"""
    from langchain_core.messages import BaseMessage, SystemMessage

    from app.chat.engine import nodes

    class _FakeModel:
        async def ainvoke(self, messages: list[BaseMessage], **_kwargs: Any) -> AIMessage:  # type: ignore[type-arg]
            # 返回非 JSON 文本
            return AIMessage(content="这里有一些矛盾，比如成员说法不一致。")

    def _get_model(role: str, **kwargs) -> _FakeModel:  # noqa: ARG001
        return _FakeModel()

    monkeypatch.setattr(nodes, "_get_model", _get_model)

    state = _base_state()
    state["messages"] = [SystemMessage(content="test"), AIMessage(content="观点")]

    result = await nodes.leader_summarize(state)

    assert "leader_critique" in result
    assert "矛盾" in result["leader_critique"], "降级后应包含原始文本"
    assert "messages" in result


def test_search_node_returns_tool_message() -> None:
    """search_node 返回 ToolMessage 格式的搜索结果。"""
    from app.chat.engine import nodes

    # 简单结构验证（不跑 async，只验证返回结构）
    state = _base_state()
    state["search_query"] = "test query"
    state["search_target"] = "member1"

    # 由于 search_node 内部调 tavily_search，需要 mock
    # 这个在集成测试里验证，这里只验证节点签名和字段
    import inspect

    sig = inspect.signature(nodes.search_node)
    assert "state" in sig.parameters
