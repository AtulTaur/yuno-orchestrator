"""Read-only endpoints for execution history and message logs."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.models.execution import Execution, Message
from app.schemas import ExecutionRead, MessageRead

router = APIRouter(prefix="/api/executions", tags=["executions"])


@router.get("", response_model=list[ExecutionRead])
async def list_executions(
    limit: int = 50,
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(Execution).order_by(Execution.started_at.desc()).limit(limit)
    )
    return result.scalars().all()


@router.get("/{execution_id}", response_model=ExecutionRead)
async def get_execution(execution_id: str, db: AsyncSession = Depends(get_db)):
    ex = await db.get(Execution, execution_id)
    if not ex:
        raise HTTPException(404, "Execution not found")
    return ex


@router.get("/{execution_id}/messages", response_model=list[MessageRead])
async def list_messages(execution_id: str, db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(Message)
        .where(Message.execution_id == execution_id)
        .order_by(Message.created_at.asc())
    )
    return result.scalars().all()
