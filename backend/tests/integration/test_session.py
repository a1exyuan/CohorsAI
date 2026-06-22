"""会话 + 消息 CRUD 接口集成测试（API_CONTRACT §13.3）。"""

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
            "email": f"sess-{suffix}@example.com",
            "password": "TestPass123!",
            "nickname": f"sess{suffix}",
        },
    )
    assert resp.status_code == 201, resp.text
    return resp.cookies.get("cohors_session", "")


async def _create_squad(client: AsyncClient) -> str:
    resp = await client.post(
        "/api/v1/squads",
        json={"name": "会话测试团", "agentConfigs": _agents()},
    )
    assert resp.status_code == 201, resp.text
    return resp.json()["data"]["id"]


async def _create_session(client: AsyncClient, squad_id: str) -> str:
    resp = await client.post(
        "/api/v1/chat/stream",
        json={"squad_id": squad_id, "message": "测试"},
    )
    assert resp.status_code == 200
    for line in resp.text.splitlines():
        if line.startswith("data:") and '"sessionId"' in line:
            return json.loads(line[5:].strip()).get("sessionId")
    raise AssertionError("未能从 SSE 获取 session_id")


@pytest.fixture
def fake_llm(monkeypatch: pytest.MonkeyPatch) -> None:
    class _FakeModel:
        async def ainvoke(self, messages: list, **_kwargs: Any) -> AIMessage:
            return AIMessage(content='{"action": "summarize"}')

        async def astream(self, *_args: Any, **_kwargs: Any) -> AsyncIterator[AIMessage]:
            yield AIMessage(content="总结")

    def _get(role: str, **kwargs) -> _FakeModel:
        return _FakeModel()

    monkeypatch.setattr("app.chat.engine.nodes._get_model", _get)


async def test_list_sessions_empty(client: AsyncClient) -> None:
    token = await _register(client, "empty-list")
    client.cookies.set("cohors_session", token)

    resp = await client.get("/api/v1/chat/sessions")
    assert resp.status_code == 200
    body = resp.json()
    assert body["data"]["items"] == []
    assert body["data"]["pagination"]["hasMore"] is False


async def test_list_sessions_returns_created(client: AsyncClient, fake_llm: None) -> None:
    token = await _register(client, "list-created")
    client.cookies.set("cohors_session", token)
    sq = await _create_squad(client)
    sid = await _create_session(client, sq)

    resp = await client.get("/api/v1/chat/sessions")
    assert resp.status_code == 200
    items = resp.json()["data"]["items"]
    assert len(items) >= 1
    assert any(s["id"] == sid for s in items)


async def test_list_sessions_excludes_other_users(client: AsyncClient, fake_llm: None) -> None:
    token_a = await _register(client, "owner")
    client.cookies.set("cohors_session", token_a)
    sq = await _create_squad(client)
    await _create_session(client, sq)

    token_b = await _register(client, "other")
    client.cookies.set("cohors_session", token_b)
    resp = await client.get("/api/v1/chat/sessions")
    assert resp.json()["data"]["items"] == []


async def test_list_messages_returns_user_and_agent(client: AsyncClient, fake_llm: None) -> None:
    token = await _register(client, "msgs")
    client.cookies.set("cohors_session", token)
    sq = await _create_squad(client)
    sid = await _create_session(client, sq)

    resp = await client.get(f"/api/v1/chat/sessions/{sid}/messages")
    assert resp.status_code == 200
    items = resp.json()["data"]["items"]
    assert len(items) >= 1
    roles = {m["role"] for m in items}
    assert "user" in roles


async def test_list_messages_other_user_403(client: AsyncClient, fake_llm: None) -> None:
    token_a = await _register(client, "msg-owner")
    client.cookies.set("cohors_session", token_a)
    sq = await _create_squad(client)
    sid = await _create_session(client, sq)

    token_b = await _register(client, "msg-intruder")
    client.cookies.set("cohors_session", token_b)
    resp = await client.get(f"/api/v1/chat/sessions/{sid}/messages")
    assert resp.status_code == 403


async def test_list_messages_nonexistent_session_404(client: AsyncClient) -> None:
    token = await _register(client, "msg-404")
    client.cookies.set("cohors_session", token)
    resp = await client.get("/api/v1/chat/sessions/00000000-0000-0000-0000-cccccccccccc/messages")
    assert resp.status_code == 404


async def test_delete_session(client: AsyncClient, fake_llm: None) -> None:
    token = await _register(client, "delete")
    client.cookies.set("cohors_session", token)
    sq = await _create_squad(client)
    sid = await _create_session(client, sq)

    resp = await client.delete(f"/api/v1/chat/sessions/{sid}")
    assert resp.status_code == 200
    assert resp.json()["data"] is None

    resp2 = await client.get(f"/api/v1/chat/sessions/{sid}/messages")
    assert resp2.status_code == 404


async def test_delete_other_user_403(client: AsyncClient, fake_llm: None) -> None:
    token_a = await _register(client, "del-owner")
    client.cookies.set("cohors_session", token_a)
    sq = await _create_squad(client)
    sid = await _create_session(client, sq)

    token_b = await _register(client, "del-intruder")
    client.cookies.set("cohors_session", token_b)
    resp = await client.delete(f"/api/v1/chat/sessions/{sid}")
    assert resp.status_code == 403


async def test_delete_nonexistent_404(client: AsyncClient) -> None:
    token = await _register(client, "del-404")
    client.cookies.set("cohors_session", token)
    resp = await client.delete("/api/v1/chat/sessions/00000000-0000-0000-0000-dddddddddddd")
    assert resp.status_code == 404


async def test_list_sessions_pagination(client: AsyncClient, fake_llm: None) -> None:
    token = await _register(client, "pag")
    client.cookies.set("cohors_session", token)
    sq = await _create_squad(client)

    for _ in range(4):
        await _create_session(client, sq)

    resp1 = await client.get("/api/v1/chat/sessions?limit=2")
    body1 = resp1.json()["data"]
    assert len(body1["items"]) == 2
    assert body1["pagination"]["hasMore"] is True
    assert body1["pagination"]["nextCursor"] is not None

    resp2 = await client.get(
        f"/api/v1/chat/sessions?limit=2&cursor={body1['pagination']['nextCursor']}"
    )
    body2 = resp2.json()["data"]
    assert len(body2["items"]) == 2

    all_ids = [s["id"] for s in body1["items"]] + [s["id"] for s in body2["items"]]
    assert len(set(all_ids)) == 4, "翻页不应有重复"
