"""响应包装一致性测试：meta.requestId 必须等于 X-Request-Id header（API_CONTRACT §3.3 / §10.1）。"""

import pytest
from httpx import AsyncClient

pytestmark = pytest.mark.integration


async def test_health_response_has_request_id(client: AsyncClient) -> None:
    resp = await client.get("/api/v1/health")
    assert resp.status_code == 200
    body = resp.json()
    header_id = resp.headers.get("x-request-id", "")
    assert header_id, "X-Request-Id header 缺失"
    assert body["meta"]["requestId"] == header_id, (
        f"body.meta.requestId={body['meta']['requestId']} 与 header={header_id} 不一致"
    )
    assert body["data"] == {"status": "ok"}


async def test_auth_register_response_has_request_id(client: AsyncClient) -> None:
    resp = await client.post(
        "/api/v1/auth/register",
        json={
            "email": "request-id@example.com",
            "password": "TestPass1!",
            "nickname": "ReqId",
        },
    )
    assert resp.status_code == 201
    body = resp.json()
    header_id = resp.headers.get("x-request-id", "")
    assert body["meta"]["requestId"] == header_id


async def test_squad_list_response_has_request_id(client: AsyncClient) -> None:
    reg = await client.post(
        "/api/v1/auth/register",
        json={
            "email": "request-id-squad@example.com",
            "password": "TestPass1!",
            "nickname": "ReqIdSq",
        },
    )
    client.cookies.set("cohors_session", reg.cookies.get("cohors_session", ""))

    resp = await client.get("/api/v1/squads")
    assert resp.status_code == 200
    body = resp.json()
    header_id = resp.headers.get("x-request-id", "")
    assert body["meta"]["requestId"] == header_id


async def test_error_response_request_id_matches_header(client: AsyncClient) -> None:
    """错误响应的 requestId 也应该和 header 一致。"""
    resp = await client.get("/api/v1/squads")  # 未登录
    assert resp.status_code == 401
    body = resp.json()
    header_id = resp.headers.get("x-request-id", "")
    assert body["error"]["requestId"] == header_id
    assert body["meta"]["requestId"] == header_id
