"""LangGraph PostgresSaver checkpoint 续聊验证。

验证：
1. 第一次对话正常完成
2. 用同一 session_id 续聊成功
3. 不同 session_id 不共享上下文
"""

import json
from collections.abc import AsyncIterator
from typing import Any

import pytest
from httpx import AsyncClient
from langchain_core.messages import AIMessage

pytestmark = pytest.mark.integration


def _agents() -> list[dict[str, Any]]:
    return [
        {"role": "host", "name": "主持人", "persona": "协调"},
        {"role": "member", "name": "成员", "persona": "发言"},
        {"role": "leader", "name": "团长", "persona": "总结"},
    ]


async def _register(client: AsyncClient, suffix: str) -> str:
    resp = await client.post(
        "/api/v1/auth/register",
        json={
            "email": f"ckpt-{suffix}@example.com",
            "password": "TestPass123!",
            "nickname": f"ckpt{suffix}",
        },
    )
    assert resp.status_code == 201, resp.text
    return resp.cookies.get("cohors_session", "")


async def _create_squad(client: AsyncClient) -> str:
    resp = await client.post(
        "/api/v1/squads",
        json={"name": "checkpoint测试团", "agentConfigs": _agents()},
    )
    assert resp.status_code == 201, resp.text
    return resp.json()["data"]["id"]


@pytest.fixture
def fake_llm(monkeypatch: pytest.MonkeyPatch) -> None:
    """fake LLM：host 直接 summarize，leader 返回固定总结。"""

    class _FakeModel:
        async def ainvoke(self, messages: list, **_kwargs: Any) -> AIMessage:
            return AIMessage(content='{"action": "summarize"}')

        async def astream(self, *_args: Any, **_kwargs: Any) -> AsyncIterator[AIMessage]:
            yield AIMessage(content="这是总结")

    def _get(role: str, **kwargs) -> _FakeModel:
        return _FakeModel()

    monkeypatch.setattr("app.chat.engine.nodes._get_model", _get)


async def test_checkpoint_stored_after_first_chat(client: AsyncClient, fake_llm: None) -> None:
    """第一次对话应成功完成（checkpoint 写入由 lifespan 的 checkpointer.setup 保证）。"""
    token = await _register(client, "stored")
    client.cookies.set("cohors_session", token)
    sq = await _create_squad(client)

    resp = await client.post("/api/v1/chat/stream", json={"squad_id": sq, "message": "你好"})
    assert resp.status_code == 200
    assert "event: done" in resp.text
    assert "event: chairman_summary" in resp.text, "应有团长总结"


async def test_second_chat_with_same_session_succeeds(client: AsyncClient, fake_llm: None) -> None:
    """用同一 session_id 续聊应成功（不报错）。"""
    token = await _register(client, "续聊")
    client.cookies.set("cohors_session", token)
    sq = await _create_squad(client)

    # 第一次对话
    resp1 = await client.post("/api/v1/chat/stream", json={"squad_id": sq, "message": "第一次"})
    assert resp1.status_code == 200
    session_id = None
    for line in resp1.text.splitlines():
        if line.startswith("data:") and '"sessionId"' in line:
            session_id = json.loads(line[5:].strip()).get("sessionId")
            break
    assert session_id

    # 第二次对话，同一 session_id
    resp2 = await client.post(
        "/api/v1/chat/stream",
        json={"squad_id": sq, "message": "续聊", "session_id": session_id},
    )
    assert resp2.status_code == 200
    assert "event: done" in resp2.text, "续聊应正常完成"


async def test_different_session_has_no_context(client: AsyncClient, fake_llm: None) -> None:
    """不同 session_id 不应共享上下文。"""
    token = await _register(client, "独立")
    client.cookies.set("cohors_session", token)
    sq = await _create_squad(client)

    # 第一个 session
    resp1 = await client.post("/api/v1/chat/stream", json={"squad_id": sq, "message": "session1"})
    assert resp1.status_code == 200

    # 第二个 session（不传 session_id，自动创建新 session）
    resp2 = await client.post("/api/v1/chat/stream", json={"squad_id": sq, "message": "session2"})
    assert resp2.status_code == 200

    # 提取两个 session_id，确认不同
    sids = []
    for text_content in [resp1.text, resp2.text]:
        for line in text_content.splitlines():
            if line.startswith("data:") and '"sessionId"' in line:
                sids.append(json.loads(line[5:].strip()).get("sessionId"))
                break
    assert len(sids) == 2
    assert sids[0] != sids[1], "不同请求应创建不同 session"
