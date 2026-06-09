"""智囊团接口集成测试（API_CONTRACT §13.2）。"""

from typing import Any

import pytest
from httpx import AsyncClient

pytestmark = pytest.mark.integration


def _agents() -> list[dict[str, Any]]:
    return [
        {"role": "host", "name": "主持人", "persona": "协调"},
        {"role": "member", "name": "成员1", "persona": "发言"},
        {"role": "leader", "name": "团长", "persona": "总结"},
    ]


async def _register(client: AsyncClient, suffix: str) -> str:
    """注册并返回 cookie 字符串。"""
    resp = await client.post(
        "/api/v1/auth/register",
        json={
            "email": f"squad-{suffix}@example.com",
            "password": "TestPass123!",
            "nickname": f"用户{suffix}",
        },
    )
    assert resp.status_code == 201, resp.text
    return resp.cookies.get("cohors_session", "")


async def test_unauthenticated_returns_401(client: AsyncClient) -> None:
    resp = await client.get("/api/v1/squads")
    assert resp.status_code == 401
    assert resp.json()["error"]["code"] == "AUTH_TOKEN_INVALID"


async def test_create_and_get_squad(client: AsyncClient) -> None:
    token = await _register(client, "create")
    client.cookies.set("cohors_session", token)

    create_resp = await client.post(
        "/api/v1/squads",
        json={"name": "我的智囊团", "agentConfigs": _agents()},
    )
    assert create_resp.status_code == 201, create_resp.text
    body = create_resp.json()
    squad_id = body["data"]["id"]
    assert body["data"]["name"] == "我的智囊团"
    assert body["data"]["isPreset"] is False
    assert len(body["data"]["agentConfigs"]) == 3

    get_resp = await client.get(f"/api/v1/squads/{squad_id}")
    assert get_resp.status_code == 200
    assert get_resp.json()["data"]["id"] == squad_id


async def test_list_excludes_other_users_private(client: AsyncClient) -> None:
    token_a = await _register(client, "list-a")
    client.cookies.set("cohors_session", token_a)
    create_a = await client.post(
        "/api/v1/squads",
        json={"name": "用户A的私有", "agentConfigs": _agents()},
    )
    a_squad_id = create_a.json()["data"]["id"]

    token_b = await _register(client, "list-b")
    client.cookies.set("cohors_session", token_b)
    list_b = await client.get("/api/v1/squads")
    items = list_b.json()["data"]["items"]
    a_visible = [s for s in items if s["id"] == a_squad_id]
    assert a_visible == [], "用户 B 不应看到用户 A 的私有 squad"


async def test_create_validation_no_host(client: AsyncClient) -> None:
    token = await _register(client, "no-host")
    client.cookies.set("cohors_session", token)

    bad_agents = [
        {"role": "member", "name": "x", "persona": "y"},
        {"role": "leader", "name": "x", "persona": "y"},
    ]
    resp = await client.post(
        "/api/v1/squads", json={"name": "缺主持人", "agentConfigs": bad_agents}
    )
    assert resp.status_code == 403
    assert resp.json()["error"]["code"] == "PERMISSION_DENIED"


async def test_patch_replaces_agent_configs(client: AsyncClient) -> None:
    token = await _register(client, "patch")
    client.cookies.set("cohors_session", token)

    create = await client.post("/api/v1/squads", json={"name": "原名", "agentConfigs": _agents()})
    squad_id = create.json()["data"]["id"]
    old_agent_ids = {a["id"] for a in create.json()["data"]["agentConfigs"]}

    new_agents = [
        {"role": "host", "name": "新主持人", "persona": "x"},
        {"role": "member", "name": "新成员", "persona": "y"},
        {"role": "leader", "name": "新团长", "persona": "z"},
    ]
    patch = await client.patch(
        f"/api/v1/squads/{squad_id}",
        json={"name": "新名", "agentConfigs": new_agents},
    )
    assert patch.status_code == 200
    body = patch.json()["data"]
    assert body["name"] == "新名"
    assert len(body["agentConfigs"]) == 3
    new_agent_ids = {a["id"] for a in body["agentConfigs"]}
    assert old_agent_ids.isdisjoint(new_agent_ids), "PATCH 应该全量替换 agent_configs"


async def test_delete_soft_deletes(client: AsyncClient) -> None:
    token = await _register(client, "delete")
    client.cookies.set("cohors_session", token)

    create = await client.post("/api/v1/squads", json={"name": "待删", "agentConfigs": _agents()})
    squad_id = create.json()["data"]["id"]

    delete = await client.delete(f"/api/v1/squads/{squad_id}")
    assert delete.status_code == 200
    assert delete.json()["data"] is None

    list_after = await client.get("/api/v1/squads")
    items = list_after.json()["data"]["items"]
    assert squad_id not in [s["id"] for s in items], "软删后 list 看不到"

    get_after = await client.get(f"/api/v1/squads/{squad_id}")
    assert get_after.status_code == 404


async def test_delete_other_users_squad_403(client: AsyncClient) -> None:
    token_a = await _register(client, "del-a")
    client.cookies.set("cohors_session", token_a)
    create = await client.post("/api/v1/squads", json={"name": "A 的", "agentConfigs": _agents()})
    squad_id = create.json()["data"]["id"]

    token_b = await _register(client, "del-b")
    client.cookies.set("cohors_session", token_b)
    delete = await client.delete(f"/api/v1/squads/{squad_id}")
    assert delete.status_code in (403, 404)


async def test_duplicate_creates_private_copy(client: AsyncClient) -> None:
    token = await _register(client, "dup")
    client.cookies.set("cohors_session", token)

    create = await client.post("/api/v1/squads", json={"name": "原版", "agentConfigs": _agents()})
    source_id = create.json()["data"]["id"]

    dup = await client.post(f"/api/v1/squads/{source_id}/duplicate")
    assert dup.status_code == 201
    body = dup.json()["data"]
    assert body["id"] != source_id
    assert body["name"] == "原版（副本）"
    assert body["isPreset"] is False
    assert len(body["agentConfigs"]) == 3


async def test_pagination_mixes_preset_and_private(client: AsyncClient) -> None:
    """翻页结果与一次性取的结果一致：无重复、无遗漏。

    Review #4：cursor 必须含 is_preset 排序键。本测试覆盖纯私有 squad 翻页
    （由 API 创建），保证 (updated_at, id) 边界正确。is_preset 边界场景需
    在跑过 alembic seed migration 的环境下验证（CI 默认不跑 seed migration）。
    """
    token = await _register(client, "pag")
    client.cookies.set("cohors_session", token)

    # 创建 6 个 squad，触发足够的翻页
    created_ids: list[str] = []
    for i in range(6):
        resp = await client.post(
            "/api/v1/squads",
            json={"name": f"pag-{i}", "agentConfigs": _agents()},
        )
        assert resp.status_code == 201
        created_ids.append(resp.json()["data"]["id"])

    # limit=100 一次取
    full = await client.get("/api/v1/squads?limit=100")
    full_ids = [s["id"] for s in full.json()["data"]["items"] if s["id"] in created_ids]

    # limit=2 翻页拿全量
    paged_ids: list[str] = []
    cursor: str | None = None
    for _ in range(20):  # 防御性
        url = f"/api/v1/squads?limit=2{f'&cursor={cursor}' if cursor else ''}"
        resp = await client.get(url)
        body = resp.json()["data"]
        paged_ids.extend(s["id"] for s in body["items"] if s["id"] in created_ids)
        if not body["pagination"]["hasMore"]:
            break
        cursor = body["pagination"]["nextCursor"]
        assert cursor is not None

    assert len(set(paged_ids)) == len(paged_ids), "翻页结果有重复"
    assert paged_ids == full_ids, f"翻页顺序与一次取不一致\nfull={full_ids}\npaged={paged_ids}"
