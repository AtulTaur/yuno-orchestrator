"""Workflow CRUD + execution endpoints."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.models.agent import Agent
from app.models.workflow import Workflow
from app.runtime.orchestrator import run_workflow
from app.schemas import (
    ExecutionRead, RunWorkflowRequest, WorkflowCreate, WorkflowRead, WorkflowUpdate,
)

router = APIRouter(prefix="/api/workflows", tags=["workflows"])


def _validate_graph(graph: dict) -> None:
    if not isinstance(graph, dict):
        raise HTTPException(400, "graph must be an object")
    nodes = graph.get("nodes", [])
    edges = graph.get("edges", [])
    if not isinstance(nodes, list) or not nodes:
        raise HTTPException(400, "graph.nodes must be a non-empty list")
    if not isinstance(edges, list):
        raise HTTPException(400, "graph.edges must be a list")
    node_ids = {n.get("id") for n in nodes}
    for n in nodes:
        if not n.get("id") or not n.get("agent_id"):
            raise HTTPException(400, "every node needs `id` and `agent_id`")
    for e in edges:
        if e.get("from") not in node_ids and e.get("from") not in ("__start__", "START"):
            raise HTTPException(400, f"edge `from` references unknown node: {e.get('from')}")
        if e.get("to") not in node_ids and e.get("to") not in ("__end__", "END"):
            raise HTTPException(400, f"edge `to` references unknown node: {e.get('to')}")


@router.get("", response_model=list[WorkflowRead])
async def list_workflows(db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Workflow).order_by(Workflow.created_at.desc()))
    return result.scalars().all()


@router.post("", response_model=WorkflowRead, status_code=201)
async def create_workflow(payload: WorkflowCreate, db: AsyncSession = Depends(get_db)):
    _validate_graph(payload.graph)
    existing = await db.execute(select(Workflow).where(Workflow.name == payload.name))
    if existing.scalar_one_or_none():
        raise HTTPException(409, f"Workflow named '{payload.name}' already exists")
    wf = Workflow(**payload.model_dump())
    db.add(wf)
    await db.commit()
    await db.refresh(wf)
    return wf


@router.get("/{workflow_id}", response_model=WorkflowRead)
async def get_workflow(workflow_id: str, db: AsyncSession = Depends(get_db)):
    wf = await db.get(Workflow, workflow_id)
    if not wf:
        raise HTTPException(404, "Workflow not found")
    return wf


@router.patch("/{workflow_id}", response_model=WorkflowRead)
async def update_workflow(
    workflow_id: str, payload: WorkflowUpdate, db: AsyncSession = Depends(get_db)
):
    wf = await db.get(Workflow, workflow_id)
    if not wf:
        raise HTTPException(404, "Workflow not found")
    data = payload.model_dump(exclude_unset=True)
    if "graph" in data:
        _validate_graph(data["graph"])
    for k, v in data.items():
        setattr(wf, k, v)
    await db.commit()
    await db.refresh(wf)
    return wf


@router.delete("/{workflow_id}", status_code=204)
async def delete_workflow(workflow_id: str, db: AsyncSession = Depends(get_db)):
    wf = await db.get(Workflow, workflow_id)
    if not wf:
        raise HTTPException(404, "Workflow not found")
    await db.delete(wf)
    await db.commit()


@router.post("/{workflow_id}/run", response_model=ExecutionRead)
async def run_workflow_endpoint(
    workflow_id: str,
    payload: RunWorkflowRequest,
    db: AsyncSession = Depends(get_db),
):
    wf = await db.get(Workflow, workflow_id)
    if not wf:
        raise HTTPException(404, "Workflow not found")

    # Load all referenced agents up front
    agent_ids = [n["agent_id"] for n in wf.graph.get("nodes", [])]
    result = await db.execute(select(Agent).where(Agent.id.in_(agent_ids)))
    agents_by_id = {a.id: a for a in result.scalars().all()}

    execution = await run_workflow(
        wf, agents_by_id, payload.input, db,
        trigger="manual", channel=payload.channel,
    )
    return execution
