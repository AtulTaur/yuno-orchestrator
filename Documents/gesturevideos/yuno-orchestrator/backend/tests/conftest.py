"""Pytest fixtures: isolated in-memory SQLite + httpx ASGI client.

We point the app at an in-memory database, init schemas, and provide an
`async_client` fixture that talks to the FastAPI app without spinning up
uvicorn.
"""
from __future__ import annotations

import os

# IMPORTANT: set test env BEFORE importing the app
os.environ["DATABASE_URL"] = "sqlite+aiosqlite:///:memory:"
os.environ.setdefault("OPENAI_API_KEY", "sk-test-key-for-tests")
os.environ.setdefault("TELEGRAM_BOT_TOKEN", "")  # disable telegram in tests

import asyncio
import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient


@pytest.fixture(scope="session")
def event_loop():
    loop = asyncio.new_event_loop()
    yield loop
    loop.close()


@pytest_asyncio.fixture
async def app_instance():
    from app.core.database import init_db, AsyncSessionLocal
    from app.seed import seed_if_empty
    from app.main import app

    await init_db()
    async with AsyncSessionLocal() as db:
        await seed_if_empty(db)
    return app


@pytest_asyncio.fixture
async def async_client(app_instance):
    transport = ASGITransport(app=app_instance)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        yield client
