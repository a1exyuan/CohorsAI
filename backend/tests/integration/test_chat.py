"""chat /stream 接口的鉴权 + squad/session 校验集成测试。

目标是测路由侧的安全语义和参数化生效，不测 LLM 输出本身。
LLM 调用通过 monkeypatch _get_model 替换为 fake，避免真打模型 API。
"""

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
            "email": f"chat-{suffix}@example.com",
            "password": "TestPass123!",
            "nickname": f"chat{suffix}",
        },
    )
    assert resp.status_code == 201, resp.text
    return resp.cookies.get("cohors_session", "")


async def _create_squad(client: AsyncClient) -> str:
    resp = await client.post(
        "/api/v1/squads", json={"name": "聊天测试团", "agentConfigs": _agents()}
    )
    assert resp.status_code == 201, resp.text
    return resp.json()["data"]["id"]


@pytest.fixture
def fake_llm(monkeypatch: pytest.MonkeyPatch) -> None:
    """让 _get_model 返回一个会立刻产出固定内容的 fake，避免真打模型 API。"""

    class _FakeModel:
        async def ainvoke(self, messages: list, **_kwargs: Any) -> AIMessage:  # type: ignore[type-arg]
            # host_router 期望 JSON 决策，给一个直接 summarize 的决策最简单
            return AIMessage(content='{"action": "summarize"}')

        async def astream(self, *_args: Any, **_kwargs: Any) -> AsyncIterator[AIMessage]:
            yield AIMessage(content="hi")

    def _get(role: str, **kwargs) -> _FakeModel:  # noqa: ARG001
        return _FakeModel()

    monkeypatch.setattr("app.chat.engine.nodes._get_model", _get)


async def test_chat_unauthenticated_returns_401(client: AsyncClient) -> None:
    resp = await client.post(
        "/api/v1/chat/stream",
        json={"squad_id": "any", "message": "你好"},
    )
    assert resp.status_code == 401
    assert resp.json()["error"]["code"] == "AUTH_TOKEN_INVALID"


async def test_chat_unknown_squad_returns_404(client: AsyncClient) -> None:
    token = await _register(client, "unknown-squad")
    client.cookies.set("cohors_session", token)
    resp = await client.post(
        "/api/v1/chat/stream",
        json={"squad_id": "00000000-0000-0000-0000-aaaaaaaaaaaa", "message": "你好"},
    )
    assert resp.status_code == 404
    assert resp.json()["error"]["code"] == "NOT_FOUND_SQUAD"


async def test_chat_other_users_squad_returns_403(client: AsyncClient) -> None:
    # 用户 A 创建私有 squad
    token_a = await _register(client, "owner")
    client.cookies.set("cohors_session", token_a)
    a_squad = await _create_squad(client)

    # 用户 B 用 A 的 squad_id
    token_b = await _register(client, "intruder")
    client.cookies.set("cohors_session", token_b)
    resp = await client.post("/api/v1/chat/stream", json={"squad_id": a_squad, "message": "hi"})
    assert resp.status_code == 403
    assert resp.json()["error"]["code"] == "PERMISSION_DENIED"


async def test_chat_unknown_session_returns_404(client: AsyncClient, fake_llm: None) -> None:  # noqa: ARG001
    token = await _register(client, "unknown-session")
    client.cookies.set("cohors_session", token)
    sq = await _create_squad(client)
    resp = await client.post(
        "/api/v1/chat/stream",
        json={
            "squad_id": sq,
            "message": "hi",
            "session_id": "00000000-0000-0000-0000-bbbbbbbbbbbb",
        },
    )
    assert resp.status_code == 404
    assert resp.json()["error"]["code"] == "NOT_FOUND_SESSION"


async def test_chat_other_users_session_returns_403(
    client: AsyncClient,
    fake_llm: None,  # noqa: ARG001
) -> None:
    # 用户 A 起一次 chat 创建 session
    token_a = await _register(client, "sess-owner")
    client.cookies.set("cohors_session", token_a)
    sq_a = await _create_squad(client)
    sse = await client.post("/api/v1/chat/stream", json={"squad_id": sq_a, "message": "hi"})
    assert sse.status_code == 200
    # 从 SSE 流的 done 事件里抓 session_id
    a_session_id: str | None = None
    for line in sse.text.splitlines():
        if line.startswith("data:") and '"sessionId"' in line:
            import json

            payload = json.loads(line[5:].strip())
            a_session_id = payload.get("sessionId")
            break
    assert a_session_id, "应能从 SSE done 事件拿到 sessionId"

    # 用户 B 拿 A 的 session_id（也用 A 的 squad，但即使 squad 是 preset 也不该让 B 写入）
    token_b = await _register(client, "sess-intruder")
    client.cookies.set("cohors_session", token_b)
    sq_b = await _create_squad(client)
    resp = await client.post(
        "/api/v1/chat/stream",
        json={"squad_id": sq_b, "message": "hi", "session_id": a_session_id},
    )
    # 因为 B 用 sq_b 试图碰 A 的 session：先校验 squad 通过（B 自己的），再校 session 不属于 B
    assert resp.status_code == 403
    assert resp.json()["error"]["code"] == "PERMISSION_DENIED"


async def test_chat_session_squad_mismatch_returns_409(
    client: AsyncClient,
    fake_llm: None,  # noqa: ARG001
) -> None:
    token = await _register(client, "mismatch")
    client.cookies.set("cohors_session", token)
    sq1 = await _create_squad(client)
    sq2 = await _create_squad(client)

    # 第一次用 sq1 起会话
    sse1 = await client.post("/api/v1/chat/stream", json={"squad_id": sq1, "message": "hi"})
    assert sse1.status_code == 200
    import json

    session_id: str | None = None
    for line in sse1.text.splitlines():
        if line.startswith("data:") and '"sessionId"' in line:
            session_id = json.loads(line[5:].strip()).get("sessionId")
            break
    assert session_id

    # 用 sq2 + sq1 的 session_id 应该 409
    resp = await client.post(
        "/api/v1/chat/stream",
        json={"squad_id": sq2, "message": "hi", "session_id": session_id},
    )
    assert resp.status_code == 409
    assert resp.json()["error"]["code"] == "CONFLICT_SESSION_SQUAD_MISMATCH"


async def test_chat_happy_path_with_user_squad(
    client: AsyncClient,
    fake_llm: None,  # noqa: ARG001
) -> None:
    """用户自建 squad，跑通 chat 流（fake LLM 直接 summarize）。"""
    token = await _register(client, "happy")
    client.cookies.set("cohors_session", token)
    sq = await _create_squad(client)

    resp = await client.post(
        "/api/v1/chat/stream",
        json={"squad_id": sq, "message": "帮我想个选题"},
    )
    assert resp.status_code == 200
    body = resp.text
    # SSE 流应跑到 leader_summarize 节点（fake LLM 直接 summarize 决策），
    # 然后下发 chairman_summary + done。fake astream 不触发 token 事件
    # 所以不强求 agent_switch 必现。
    assert "event: chairman_summary" in body
    assert "event: done" in body
