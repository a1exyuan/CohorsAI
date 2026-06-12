"""鉴权接口集成测试（API_CONTRACT §13.1）。"""

import pytest
from httpx import AsyncClient

pytestmark = pytest.mark.integration


async def test_register_success(client: AsyncClient) -> None:
    resp = await client.post(
        "/api/v1/auth/register",
        json={"email": "auth-test@example.com", "password": "TestPass123!", "nickname": "测试用户"},
    )
    assert resp.status_code == 201
    body = resp.json()
    assert body["data"]["user"]["nickname"] == "测试用户"
    assert body["data"]["user"]["tier"] == "free"
    assert "cohors_session" in resp.cookies


async def test_register_duplicate_email(client: AsyncClient) -> None:
    payload = {"email": "dup@example.com", "password": "TestPass123!", "nickname": "用户1"}
    resp1 = await client.post("/api/v1/auth/register", json=payload)
    assert resp1.status_code == 201

    resp2 = await client.post(
        "/api/v1/auth/register",
        json={"email": "dup@example.com", "password": "OtherPass123!", "nickname": "用户2"},
    )
    assert resp2.status_code == 409
    assert resp2.json()["error"]["code"] == "CONFLICT_EMAIL_EXISTS"


async def test_register_validation_empty_body(client: AsyncClient) -> None:
    resp = await client.post("/api/v1/auth/register", json={})
    assert resp.status_code == 422
    assert resp.json()["error"]["code"] == "VALIDATION_ERROR"
    assert "fieldErrors" in resp.json()["error"]


async def test_register_validation_short_password(client: AsyncClient) -> None:
    resp = await client.post(
        "/api/v1/auth/register",
        json={"email": "short@example.com", "password": "123", "nickname": "用户"},
    )
    assert resp.status_code == 422


async def test_login_success(client: AsyncClient) -> None:
    await client.post(
        "/api/v1/auth/register",
        json={"email": "login@example.com", "password": "TestPass123!", "nickname": "登录用户"},
    )

    resp = await client.post(
        "/api/v1/auth/login",
        json={"email": "login@example.com", "password": "TestPass123!"},
    )
    assert resp.status_code == 200
    assert resp.json()["data"]["user"]["nickname"] == "登录用户"
    assert "cohors_session" in resp.cookies


async def test_login_wrong_password(client: AsyncClient) -> None:
    await client.post(
        "/api/v1/auth/register",
        json={"email": "wrong@example.com", "password": "TestPass123!", "nickname": "用户"},
    )

    resp = await client.post(
        "/api/v1/auth/login",
        json={"email": "wrong@example.com", "password": "WrongPass123!"},
    )
    assert resp.status_code == 401
    assert resp.json()["error"]["code"] == "AUTH_INVALID_CREDENTIALS"


async def test_login_nonexistent_email(client: AsyncClient) -> None:
    resp = await client.post(
        "/api/v1/auth/login",
        json={"email": "nonexistent@example.com", "password": "TestPass123!"},
    )
    assert resp.status_code == 401
    assert resp.json()["error"]["code"] == "AUTH_INVALID_CREDENTIALS"


async def test_logout(client: AsyncClient) -> None:
    await client.post(
        "/api/v1/auth/register",
        json={"email": "logout@example.com", "password": "TestPass123!", "nickname": "登出用户"},
    )

    resp = await client.post("/api/v1/auth/logout")
    assert resp.status_code == 200
    assert resp.json()["data"] is None
    # cookie 应被清除
    cookie = resp.cookies.get("cohors_session")
    assert cookie is None or cookie == ""


async def test_protected_endpoint_without_login(client: AsyncClient) -> None:
    resp = await client.get("/api/v1/squads")
    assert resp.status_code == 401
    assert resp.json()["error"]["code"] == "AUTH_TOKEN_INVALID"


async def test_protected_endpoint_with_invalid_token(client: AsyncClient) -> None:
    client.cookies.set("cohors_session", "invalid-token-value")
    resp = await client.get("/api/v1/squads")
    assert resp.status_code == 401
    assert resp.json()["error"]["code"] == "AUTH_TOKEN_INVALID"
