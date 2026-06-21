"""决策校验器单元测试（validate_decision）。"""

from typing import Any

from app.chat.engine import AgentSpec, ChatState, SquadContext
from app.chat.engine.nodes import (
    MAX_SPEAK_PER_MEMBER,
    validate_decision,
)


def _ctx() -> SquadContext:
    return SquadContext(
        squad_id="test",
        name="测试",
        agents=(
            AgentSpec(id="host", role="host", name="主持人", persona="协调"),
            AgentSpec(id="m1", role="member", name="成员1", persona="发言"),
            AgentSpec(id="m2", role="member", name="成员2", persona="发言"),
            AgentSpec(id="leader", role="leader", name="团长", persona="总结"),
        ),
    )


def _state(**overrides: Any) -> ChatState:
    base: dict[str, Any] = {
        "messages": [],
        "next_agent": "",
        "turn_count": 0,
        "squad_context": _ctx(),
        "search_query": "",
        "search_target": "",
        "search_failed_count": 0,
        "leader_critique": "",
        "speak_count": {},
    }
    base.update(overrides)
    return base  # type: ignore[return-value]


members = ["m1", "m2"]


def test_first_turn_assign_forced_to_ask_user() -> None:
    """第一轮寒暄，LLM 选 assign → 强制改成 ask_user。"""
    state = _state(turn_count=0)
    action, agent_id = validate_decision("assign", "m1", state, members)
    assert action == "ask_user"


def test_summarize_blocked_before_min_turns() -> None:
    """turn_count < MIN 时 LLM 选 summarize → 强制改成 assign。"""
    state = _state(turn_count=1)
    action, agent_id = validate_decision("summarize", "", state, members)
    assert action == "assign"
    assert agent_id in members


def test_summarize_forced_near_max_turns() -> None:
    """turn_count >= 8 时 LLM 选 assign → 强制改成 summarize。"""
    state = _state(turn_count=8)
    action, _ = validate_decision("assign", "m1", state, members)
    assert action == "summarize"


def test_speak_count_limit() -> None:
    """成员发言次数达上限 → 强制换人或 summarize。"""
    state = _state(turn_count=3, speak_count={"m1": MAX_SPEAK_PER_MEMBER, "m2": 0})
    action, agent_id = validate_decision("assign", "m1", state, members)
    assert action == "assign"
    assert agent_id == "m2"


def test_speak_count_all_max_forces_summarize() -> None:
    """所有成员都到上限 → 强制 summarize。"""
    state = _state(
        turn_count=5,
        speak_count={"m1": MAX_SPEAK_PER_MEMBER, "m2": MAX_SPEAK_PER_MEMBER},
    )
    action, _ = validate_decision("assign", "m1", state, members)
    assert action == "summarize"


def test_no_consecutive_same_member() -> None:
    """连续同一成员 → 强制换人。"""
    state = _state(turn_count=3, next_agent="m1", speak_count={"m1": 1, "m2": 0})
    action, agent_id = validate_decision("assign", "m1", state, members)
    assert action == "assign"
    assert agent_id == "m2"


def test_search_blocked_after_failure() -> None:
    """搜索已失败 → 拒绝再次搜索。"""
    state = _state(search_failed_count=1, speak_count={"m1": 0, "m2": 0})
    action, agent_id = validate_decision("search", "m1", state, members)
    assert action == "assign"
    assert agent_id in members


def test_valid_assign_passes_through() -> None:
    """正常 assign 决策通过校验不变。"""
    state = _state(turn_count=3, speak_count={"m1": 1, "m2": 0}, next_agent="m1")
    action, agent_id = validate_decision("assign", "m2", state, members)
    assert action == "assign"
    assert agent_id == "m2"


def test_valid_summarize_passes_through() -> None:
    """足够轮次后的 summarize 通过校验。"""
    state = _state(turn_count=5, speak_count={"m1": 2, "m2": 1})
    action, _ = validate_decision("summarize", "", state, members)
    assert action == "summarize"
