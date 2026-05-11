"""Critical-path test: agent invocation persists messages we can read back."""
from unittest.mock import patch
from datetime import datetime

import pytest

pytestmark = pytest.mark.asyncio


async def test_messages_round_trip(async_client):
    """Create an agent, fake-run it, and verify message log endpoint returns rows."""
    from app.api import agents as agents_api
    from app.models.execution import Execution, Message
    from app.core.database import AsyncSessionLocal

    r = await async_client.post(
        "/api/agents",
        json={
            "name": "Echo",
            "role": "echo bot",
            "system_prompt": "Just echo the user.",
            "tools": [],
        },
    )
    agent_id = r.json()["id"]

    # Build a fake execution + persisted messages directly
    async with AsyncSessionLocal() as db:
        ex = Execution(agent_id=agent_id, status="completed", input="hi", output="hi")
        db.add(ex)
        await db.flush()

        db.add_all([
            Message(execution_id=ex.id, role="human", sender="user",
                    recipient="Echo", channel="web", content="hi"),
            Message(execution_id=ex.id, role="agent", sender="Echo",
                    recipient="user", channel="web", content="hi back"),
        ])
        await db.commit()
        ex_id = ex.id

    r = await async_client.get(f"/api/executions/{ex_id}/messages")
    assert r.status_code == 200
    msgs = r.json()
    assert len(msgs) == 2
    assert msgs[0]["role"] == "human"
    assert msgs[1]["sender"] == "Echo"


async def test_event_bus_publishes(async_client):
    """The event bus is the live channel — verify subscribe/publish round trip."""
    from app.runtime.events import bus

    q = await bus.subscribe("exec-test")
    await bus.publish("exec-test", {"type": "demo", "msg": "hello"})
    event = await q.get()
    assert event["type"] == "demo"
    assert event["execution_id"] == "exec-test"
    await bus.unsubscribe(q, "exec-test")
