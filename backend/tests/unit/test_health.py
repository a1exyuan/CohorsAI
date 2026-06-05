import pytest
from httpx import AsyncClient


@pytest.mark.unit
async def test_health_returns_ok(client: AsyncClient) -> None:
    resp = await client.get("/api/v1/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["data"]["status"] == "ok"
    assert "requestId" in body["meta"]
