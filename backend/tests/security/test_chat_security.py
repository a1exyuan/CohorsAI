"""chat 端点安全测试（TESTING_GUIDE §1.8）。

覆盖场景：
- SSE 流鉴权：未登录 / 伪造 cookie
- 跨用户 session 隔离
- 跨用户 squad 隔离
- 会话 DELETE / 消息 GET 越权
- 搜索失败边界
"""

from typing import Any

import pytest
from httpx import AsyncClient

pytestmark = pytest.mark.security


def _agents() -> list[dict[str, Any]]:
    return [
        {"role": "host", "name": "主持人", "persona": "协调"},
        {"role": "leader", "name": "团长", "persona": "总结"},
    ]


async def _register(client: AsyncClient, suffix: str) -> str:
    resp = await client.post(
        "/api/v1/auth/register",
        json={
            "email": f"chatsec-{suffix}@example.com",
            "password": "TestPass123!",
            "nickname": f"chatsec{suffix}",
        },
    )
    assert resp.status_code == 201, resp.text
    return resp.cookies.get("cohors_session", "")


async def _create_squad(client: AsyncClient, name: str = "安全测试团") -> str:
    resp = await client.post(
        "/api/v1/squads",
        json={"name": name, "agentConfigs": _agents()},
    )
    assert resp.status_code == 201, resp.text
    return resp.json()["data"]["id"]


async def _start_chat(client: AsyncClient, squad_id: str) -> str:
    """发起一次 chat，返回 session_id（从 SSE done 事件解析）。"""
    resp = await client.post(
        "/api/v1/chat/stream",
        json={"squad_id": squad_id, "message": "hello"},
    )
    assert resp.status_code == 200, resp.text
    import json

    for line in resp.text.splitlines():
        if line.startswith("data:") and '"sessionId"' in line:
            return json.loads(line[5:].strip())["sessionId"]
    raise RuntimeError("未找到 sessionId")


# ──── SSE 鉴权 ──────────────────────────────────────────────────────────────


async def test_stream_unauthenticated_returns_401(client: AsyncClient) -> None:
    """未登录 POST /chat/stream → 401。"""
    resp = await client.post("/api/v1/chat/stream", json={"squad_id": "x", "message": "hi"})
    assert resp.status_code == 401
    assert resp.json()["error"]["code"] in ("AUTH_TOKEN_INVALID", "AUTH_TOKEN_EXPIRED")


async def test_stream_fake_token_returns_401(client: AsyncClient) -> None:
    """伪造 cookie → 401。"""
    client.cookies.set("cohors_session", "fake-token-abc123")
    resp = await client.post("/api/v1/chat/stream", json={"squad_id": "x", "message": "hi"})
    assert resp.status_code == 401
    assert resp.json()["error"]["code"] == "AUTH_TOKEN_INVALID"


# ──── 跨用户隔离 ────────────────────────────────────────────────────────────


async def test_stream_other_user_session_returns_403(client: AsyncClient) -> None:
    """用户 A 的 session，用户 B 不能用。"""
    token_a = await _register(client, "sess-a")
    client.cookies.set("cohors_session", token_a)
    sq_a = await _create_squad(client, "A的团")

    # A 发起 chat，拿到 session_id
    resp_a = await client.post(
        "/api/v1/chat/stream",
        json={"squad_id": sq_a, "message": "A的对话"},
    )
    assert resp_a.status_code == 200
    import json

    a_session_id: str | None = None
    for line in resp_a.text.splitlines():
        if line.startswith("data:") and '"sessionId"' in line:
            a_session_id = json.loads(line[5:].strip()).get("sessionId")
            break

    # B 拿 A 的 session_id
    token_b = await _register(client, "sess-b")
    client.cookies.set("cohors_session", token_b)
    resp_b = await client.post(
        "/api/v1/chat/stream",
        json={"squad_id": sq_a, "message": "B的对话", "session_id": a_session_id},
    )
    assert resp_b.status_code == 403
    assert resp_b.json()["error"]["code"] == "PERMISSION_DENIED"


async def test_stream_other_user_squad_returns_403(client: AsyncClient) -> None:
    """用户 A 的私有 squad，用户 B 不能用。"""
    token_a = await _register(client, "squad-a")
    client.cookies.set("cohors_session", token_a)
    sq_a = await _create_squad(client, "A的私有团")

    token_b = await _register(client, "squad-b")
    client.cookies.set("cohors_session", token_b)
    resp = await client.post(
        "/api/v1/chat/stream",
        json={"squad_id": sq_a, "message": "hi"},
    )
    assert resp.status_code == 403
    assert resp.json()["error"]["code"] == "PERMISSION_DENIED"


# ──── 会话接口权限 ──────────────────────────────────────────────────────────


async def test_delete_session_other_user_returns_403(client: AsyncClient) -> None:
    """用户 A 的 session，用户 B 不能删除。"""
    token_a = await _register(client, "del-a")
    client.cookies.set("cohors_session", token_a)
    sq = await _create_squad(client, "del团")
    a_session_id = await _start_chat(client, sq)

    token_b = await _register(client, "del-b")
    client.cookies.set("cohors_session", token_b)
    resp = await client.delete(f"/api/v1/chat/sessions/{a_session_id}")
    assert resp.status_code in (403, 404)


async def test_list_messages_other_user_returns_403(client: AsyncClient) -> None:
    """用户 A 的 session，用户 B 不能读消息。"""
    token_a = await _register(client, "msg-a")
    client.cookies.set("cohors_session", token_a)
    sq = await _create_squad(client, "msg团")
    a_session_id = await _start_chat(client, sq)

    token_b = await _register(client, "msg-b")
    client.cookies.set("cohors_session", token_b)
    resp = await client.get(f"/api/v1/chat/sessions/{a_session_id}/messages")
    assert resp.status_code in (403, 404)


# ──── 搜索失败边界 ──────────────────────────────────────────────────────────


async def test_stream_invalid_squad_returns_404(client: AsyncClient) -> None:
    """不存在的 squad_id → 404。"""
    token = await _register(client, "404")
    client.cookies.set("cohors_session", token)
    resp = await client.post(
        "/api/v1/chat/stream",
        json={"squad_id": "00000000-0000-0000-0000-aaaaaaaaaaaa", "message": "hi"},
    )
    assert resp.status_code == 404
    assert resp.json()["error"]["code"] == "NOT_FOUND_SQUAD"


async def test_stream_session_squad_mismatch_returns_409(client: AsyncClient) -> None:
    """session 和 squad 不一致 → 409。"""
    token = await _register(client, "mismatch")
    client.cookies.set("cohors_session", token)
    sq1 = await _create_squad(client, "m1")
    sq2 = await _create_squad(client, "m2")

    # sq1 会话
    resp1 = await client.post(
        "/api/v1/chat/stream",
        json={"squad_id": sq1, "message": "m1"},
    )
    assert resp1.status_code == 200
    import json

    session_id: str | None = None
    for line in resp1.text.splitlines():
        if line.startswith("data:") and '"sessionId"' in line:
            session_id = json.loads(line[5:].strip()).get("sessionId")
            break

    # sq2 + sq1 的 session_id → 409
    resp = await client.post(
        "/api/v1/chat/stream",
        json={"squad_id": sq2, "message": "m2", "session_id": session_id},
    )
    assert resp.status_code == 409
    assert resp.json()["error"]["code"] == "CONFLICT_SESSION_SQUAD_MISMATCH"
