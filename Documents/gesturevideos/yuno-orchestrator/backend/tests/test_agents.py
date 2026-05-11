"""Critical-path tests for the agent CRUD API."""
import pytest


pytestmark = pytest.mark.asyncio


async def test_health(async_client):
    r = await async_client.get("/api/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"


async def test_seed_agents_present(async_client):
    r = await async_client.get("/api/agents")
    assert r.status_code == 200
    names = {a["name"] for a in r.json()}
    assert {"Researcher", "Writer", "Concierge"}.issubset(names)


async def test_create_agent(async_client):
    r = await async_client.post(
        "/api/agents",
        json={
            "name": "Tester",
            "role": "QA bot",
            "system_prompt": "Test things.",
            "model": "gpt-4o-mini",
            "tools": ["calculator"],
            "channels": ["web"],
        },
    )
    assert r.status_code == 201, r.text
    data = r.json()
    assert data["name"] == "Tester"
    assert data["tools"] == ["calculator"]
    assert "id" in data


async def test_create_agent_unknown_tool_rejected(async_client):
    r = await async_client.post(
        "/api/agents",
        json={
            "name": "BadAgent",
            "role": "x",
            "system_prompt": "x",
            "tools": ["nonexistent_tool"],
        },
    )
    assert r.status_code == 400


async def test_update_and_delete_agent(async_client):
    r = await async_client.post(
        "/api/agents",
        json={"name": "Temp", "role": "x", "system_prompt": "y"},
    )
    assert r.status_code == 201
    aid = r.json()["id"]

    r = await async_client.patch(f"/api/agents/{aid}", json={"description": "updated"})
    assert r.status_code == 200
    assert r.json()["description"] == "updated"

    r = await async_client.delete(f"/api/agents/{aid}")
    assert r.status_code == 204

    r = await async_client.get(f"/api/agents/{aid}")
    assert r.status_code == 404


async def test_list_tools(async_client):
    r = await async_client.get("/api/agents/_/tools")
    assert r.status_code == 200
    names = {t["name"] for t in r.json()}
    assert {"calculator", "web_search", "fetch_url"}.issubset(names)
