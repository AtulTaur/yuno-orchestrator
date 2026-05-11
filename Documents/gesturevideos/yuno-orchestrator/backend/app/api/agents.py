"""Agent CRUD + invocation endpoints."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.models.agent import Agent
from app.runtime import tools as tools_mod
from app.runtime.orchestrator import run_single_agent
from app.schemas import (
    AgentCreate, AgentRead, AgentUpdate, ExecutionRead, RunAgentRequest,
)

router = APIRouter(prefix="/api/agents", tags=["agents"])


@router.get("", response_model=list[AgentRead])
async def list_agents(db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Agent).order_by(Agent.created_at.desc()))
    return result.scalars().all()


@router.post("", response_model=AgentRead, status_code=201)
async def create_agent(payload: AgentCreate, db: AsyncSession = Depends(get_db)):
    # Validate tools
    invalid = [t for t in payload.tools if t not in tools_mod.TOOL_REGISTRY]
    if invalid:
        raise HTTPException(400, f"Unknown tools: {invalid}")

    existing = await db.execute(select(Agent).where(Agent.name == payload.name))
    if existing.scalar_one_or_none():
        raise HTTPException(409, f"Agent named '{payload.name}' already exists")

    agent = Agent(**payload.model_dump())
    db.add(agent)
    await db.commit()
    await db.refresh(agent)
    return agent


@router.get("/{agent_id}", response_model=AgentRead)
async def get_agent(agent_id: str, db: AsyncSession = Depends(get_db)):
    agent = await db.get(Agent, agent_id)
    if not agent:
        raise HTTPException(404, "Agent not found")
    return agent


@router.patch("/{agent_id}", response_model=AgentRead)
async def update_agent(
    agent_id: str, payload: AgentUpdate, db: AsyncSession = Depends(get_db)
):
    agent = await db.get(Agent, agent_id)
    if not agent:
        raise HTTPException(404, "Agent not found")

    data = payload.model_dump(exclude_unset=True)
    if "tools" in data:
        invalid = [t for t in data["tools"] if t not in tools_mod.TOOL_REGISTRY]
        if invalid:
            raise HTTPException(400, f"Unknown tools: {invalid}")
    for k, v in data.items():
        setattr(agent, k, v)
    await db.commit()
    await db.refresh(agent)
    return agent


@router.delete("/{agent_id}", status_code=204)
async def delete_agent(agent_id: str, db: AsyncSession = Depends(get_db)):
    agent = await db.get(Agent, agent_id)
    if not agent:
        raise HTTPException(404, "Agent not found")
    await db.delete(agent)
    await db.commit()


@router.post("/{agent_id}/run", response_model=ExecutionRead)
async def run_agent(
    agent_id: str,
    payload: RunAgentRequest,
    db: AsyncSession = Depends(get_db),
):
    agent = await db.get(Agent, agent_id)
    if not agent:
        raise HTTPException(404, "Agent not found")

    execution = await run_single_agent(
        agent, payload.input, db,
        trigger="manual", channel=payload.channel,
    )
    return execution


@router.get("/_/tools")
async def get_available_tools():
    return tools_mod.list_tools()
