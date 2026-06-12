"""鉴权安全测试（TESTING_GUIDE §1.8）。

覆盖场景：
- token 篡改
- 过期/无效 token
- 跨用户资源访问
- 加密字段不在 DB 存明文
"""

import pytest
from httpx import AsyncClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

pytestmark = pytest.mark.security


async def _register(client: AsyncClient, suffix: str) -> str:
    resp = await client.post(
        "/api/v1/auth/register",
        json={
            "email": f"sec-{suffix}@example.com",
            "password": "TestPass123!",
            "nickname": f"sec{suffix}",
        },
    )
    assert resp.status_code == 201, resp.text
    return resp.cookies.get("cohors_session", "")


async def test_rejected_invalid_token(client: AsyncClient) -> None:
    client.cookies.set("cohors_session", "totally-bogus-token")
    resp = await client.get("/api/v1/squads")
    assert resp.status_code == 401
    assert resp.json()["error"]["code"] == "AUTH_TOKEN_INVALID"


async def test_rejected_empty_token(client: AsyncClient) -> None:
    client.cookies.set("cohors_session", "")
    resp = await client.get("/api/v1/squads")
    assert resp.status_code == 401


async def test_other_user_squad_inaccessible(client: AsyncClient) -> None:
    token_a = await _register(client, "owner")
    client.cookies.set("cohors_session", token_a)
    create = await client.post(
        "/api/v1/squads",
        json={
            "name": "A的私有团",
            "agentConfigs": [
                {"role": "host", "name": "主持", "persona": "x"},
                {"role": "leader", "name": "团长", "persona": "y"},
            ],
        },
    )
    assert create.status_code == 201
    squad_id = create.json()["data"]["id"]

    token_b = await _register(client, "intruder")
    client.cookies.set("cohors_session", token_b)
    resp = await client.get(f"/api/v1/squads/{squad_id}")
    assert resp.status_code == 403
    assert resp.json()["error"]["code"] == "PERMISSION_DENIED"


async def test_other_user_squad_not_deletable(client: AsyncClient) -> None:
    token_a = await _register(client, "del-owner")
    client.cookies.set("cohors_session", token_a)
    create = await client.post(
        "/api/v1/squads",
        json={
            "name": "不可删",
            "agentConfigs": [
                {"role": "host", "name": "主持", "persona": "x"},
                {"role": "leader", "name": "团长", "persona": "y"},
            ],
        },
    )
    squad_id = create.json()["data"]["id"]

    token_b = await _register(client, "del-attacker")
    client.cookies.set("cohors_session", token_b)
    resp = await client.delete(f"/api/v1/squads/{squad_id}")
    assert resp.status_code in (403, 404)


async def test_email_encrypted_not_plaintext(db: AsyncSession) -> None:
    """验证用户邮箱在 DB 中不是明文存储。"""
    from app.auth.models import User
    from app.core.security import hash_password

    user = User(
        email_encrypted="plaintext-check@example.com",
        email_hash="dummy_hash_for_test",
        password_hash=hash_password("TestPass123!"),
        nickname="加密测试",
    )
    db.add(user)
    await db.flush()

    raw = await db.execute(
        text("SELECT email_encrypted FROM users WHERE id = :id"),
        {"id": user.id},
    )
    stored = raw.scalar()
    assert stored is not None
    assert stored != "plaintext-check@example.com", "DB 中不应存明文邮箱"
    await db.rollback()


async def test_message_content_encrypted_not_plaintext(db: AsyncSession) -> None:
    """验证消息内容在 DB 中不是明文存储。"""
    from app.auth.models import User
    from app.chat.models import Message, Session
    from app.core.security import hash_password
    from app.squad.models import Squad

    user = User(
        email_encrypted="msg-encrypt@example.com",
        email_hash="msg_encrypt_hash",
        password_hash=hash_password("TestPass123!"),
        nickname="消息加密测试",
    )
    db.add(user)
    await db.flush()

    squad = Squad(user_id=user.id, name="测试团")
    db.add(squad)
    await db.flush()

    session = Session(user_id=user.id, squad_id=squad.id)
    db.add(session)
    await db.flush()

    msg = Message(
        session_id=session.id,
        seq=1,
        role="user",
        content_encrypted="这是秘密消息内容",
        message_type="text",
    )
    db.add(msg)
    await db.flush()

    raw = await db.execute(
        text("SELECT content_encrypted FROM messages WHERE id = :id"),
        {"id": msg.id},
    )
    stored = raw.scalar()
    assert stored is not None
    assert stored != "这是秘密消息内容", "DB 中不应存明文消息"
    await db.rollback()
