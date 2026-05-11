"""FastAPI entry-point. Run with: uvicorn app.main:app --reload"""
from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from loguru import logger
import os

from app.api import agents, executions, workflows, ws
from app.channels.telegram import start_telegram, stop_telegram
from app.core.config import settings
from app.core.database import AsyncSessionLocal, init_db
from app.scheduler import start_scheduler, stop_scheduler
from app.seed import seed_if_empty


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Starting Yuno Orchestrator…")
    await init_db()
    async with AsyncSessionLocal() as db:
        await seed_if_empty(db)
    await start_scheduler()
    await start_telegram()
    yield
    logger.info("Shutting down…")
    await stop_telegram()
    await stop_scheduler()


app = FastAPI(
    title="Yuno Agent Orchestrator",
    description="A platform for creating, configuring and orchestrating AI agents.",
    version="0.1.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list + ["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(agents.router)
app.include_router(workflows.router)
app.include_router(executions.router)
app.include_router(ws.router)


@app.get("/api/health")
async def health():
    return {
        "status": "ok",
        "openai_configured": bool(settings.openai_api_key),
        "anthropic_configured": bool(settings.anthropic_api_key),
        "telegram_configured": bool(settings.telegram_bot_token),
    }


# Optional: serve the built frontend if it exists. Enables single-port deployment.
_FRONTEND_DIST = os.path.join(os.path.dirname(__file__), "..", "..", "frontend", "dist")
if os.path.isdir(_FRONTEND_DIST):
    app.mount("/", StaticFiles(directory=_FRONTEND_DIST, html=True), name="frontend")
