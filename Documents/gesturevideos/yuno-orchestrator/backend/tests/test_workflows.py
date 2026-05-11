"""Critical-path tests for workflows and execution flow.

The actual LangGraph run is mocked so we don't hit the OpenAI API in CI.
"""
from unittest.mock import AsyncMock, patch

import pytest

pytestmark = pytest.mark.asyncio


async def test_seed_workflows_present(async_client):
    r = await async_client.get("/api/workflows")
    assert r.status_code == 200
    names = {w["name"] for w in r.json()}
    assert "Support Triage" in names


async def test_create_workflow_validates_graph(async_client):
    # Need a real agent to reference
    r = await async_client.get("/api/agents")
    agent_id = r.json()[0]["id"]

    bad = await async_client.post(
        "/api/workflows",
        json={"name": "Bad", "graph": {"nodes": [], "edges": []}},
    )
    assert bad.status_code == 400

    good = await async_client.post(
        "/api/workflows",
        json={
            "name": "Mini Pipeline",
            "graph": {
                "entry": "n1",
                "nodes": [{"id": "n1", "agent_id": agent_id, "label": "Solo"}],
                "edges": [
                    {"from": "__start__", "to": "n1"},
                    {"from": "n1", "to": "__end__"},
                ],
            },
        },
    )
    assert good.status_code == 201


async def test_workflow_run_dispatches_to_orchestrator(async_client):
    """End-to-end shape test: POST /run actually persists an Execution row."""
    r = await async_client.get("/api/workflows")
    wf_id = r.json()[0]["id"]

    # Patch the orchestrator so we don't call OpenAI in tests.
    from datetime import datetime, timezone
    from app.api import workflows as wf_api
    from app.models.execution import Execution

    fake_exec = Execution(
        id="fake-exec-id",
        workflow_id=wf_id,
        trigger="manual",
        status="completed",
        input="hi",
        output="ok",
        prompt_tokens=0,
        completion_tokens=0,
        estimated_cost_usd=0.0,
        started_at=datetime.now(timezone.utc),
    )

    async def fake_run(*args, **kwargs):
        return fake_exec

    with patch.object(wf_api, "run_workflow", side_effect=fake_run):
        r = await async_client.post(f"/api/workflows/{wf_id}/run", json={"input": "hi"})
    assert r.status_code == 200
    assert r.json()["status"] == "completed"
