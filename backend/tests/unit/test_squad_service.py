"""智囊团 service 单元测试。"""

import pytest

from app.squad import service
from app.squad.schemas import (
    AgentConfigIn,
    CreateSquadRequest,
    UpdateSquadRequest,
)


def _agents(host: int = 1, member: int = 1, leader: int = 1) -> list[AgentConfigIn]:
    out: list[AgentConfigIn] = []
    for _ in range(host):
        out.append(AgentConfigIn(role="host", name="主持人", persona="协调讨论"))
    for i in range(member):
        out.append(AgentConfigIn(role="member", name=f"成员{i + 1}", persona="负责发言"))
    for _ in range(leader):
        out.append(AgentConfigIn(role="leader", name="团长", persona="总结"))
    return out


def test_validate_agent_configs_requires_host() -> None:
    from app.core.exceptions import PermissionDenied

    with pytest.raises(PermissionDenied):
        service._validate_agent_configs(_agents(host=0, member=1, leader=1))


def test_validate_agent_configs_requires_leader() -> None:
    from app.core.exceptions import PermissionDenied

    with pytest.raises(PermissionDenied):
        service._validate_agent_configs(_agents(host=1, member=1, leader=0))


def test_validate_agent_configs_passes() -> None:
    service._validate_agent_configs(_agents(host=1, member=2, leader=1))


def test_cursor_roundtrip() -> None:
    from datetime import UTC, datetime

    now = datetime.now(UTC)
    cursor = service._encode_cursor(True, now, "abc-123")
    decoded_preset, decoded_at, decoded_id = service._decode_cursor(cursor)
    assert decoded_preset is True
    assert decoded_id == "abc-123"
    assert abs((decoded_at - now).total_seconds()) < 1


def test_cursor_roundtrip_private() -> None:
    from datetime import UTC, datetime

    cursor = service._encode_cursor(False, datetime.now(UTC), "xyz")
    decoded_preset, _, _ = service._decode_cursor(cursor)
    assert decoded_preset is False


def test_create_request_min_agents() -> None:
    """min_length=2 校验：单个 agent 应该被 Pydantic 拒绝。"""
    from pydantic import ValidationError

    with pytest.raises(ValidationError):
        CreateSquadRequest(name="x", agent_configs=_agents(host=1, member=0, leader=0))


def test_update_request_optional_fields() -> None:
    """所有字段都可选，空 body 是合法的。"""
    body = UpdateSquadRequest()
    assert body.name is None
    assert body.description is None
    assert body.agent_configs is None
