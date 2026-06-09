"""请求体校验错误响应格式集成测试（API_CONTRACT §3.2）。

FastAPI 默认抛 RequestValidationError 返回 {"detail": ...}，必须被
全局 handler 转成 {error, meta} 格式。
"""

from typing import Any

import pytest
from httpx import AsyncClient

pytestmark = pytest.mark.integration


def _assert_validation_shape(body: dict[str, Any], expected_field: str | None = None) -> None:
    assert "error" in body, body
    assert "meta" in body, body
    assert body["error"]["code"] == "VALIDATION_ERROR"
    assert body["error"]["message"] == "请求参数有误"
    assert "fieldErrors" in body["error"]
    assert "requestId" in body["error"]
    assert body["meta"]["requestId"] == body["error"]["requestId"]
    if expected_field is not None:
        assert expected_field in body["error"]["fieldErrors"], body["error"]["fieldErrors"]


async def test_empty_body_returns_validation_error(client: AsyncClient) -> None:
    """空 body 应该返回 VALIDATION_ERROR 而不是 FastAPI 默认 detail 格式。"""
    resp = await client.post("/api/v1/auth/register", json={})
    assert resp.status_code == 422
    body = resp.json()
    assert "detail" not in body, "不应再走 FastAPI 默认格式"
    _assert_validation_shape(body, expected_field="email")


async def test_missing_field_returns_validation_error(client: AsyncClient) -> None:
    """缺字段应该被点名。"""
    resp = await client.post(
        "/api/v1/auth/register", json={"email": "x@y.com", "password": "TestPass1!"}
    )
    assert resp.status_code == 422
    _assert_validation_shape(resp.json(), expected_field="nickname")


async def test_invalid_email_returns_validation_error(client: AsyncClient) -> None:
    """非法 email 格式应该被点名。"""
    resp = await client.post(
        "/api/v1/auth/register",
        json={"email": "not-an-email", "password": "TestPass1!", "nickname": "T"},
    )
    assert resp.status_code == 422
    _assert_validation_shape(resp.json(), expected_field="email")


async def test_field_errors_strip_body_prefix(client: AsyncClient) -> None:
    """fieldErrors 的 key 应该是干净的字段名，不含 'body.' 前缀。"""
    resp = await client.post("/api/v1/auth/register", json={})
    body = resp.json()
    for key in body["error"]["fieldErrors"]:
        assert not key.startswith("body."), f"key 不该有 body. 前缀：{key}"
