"""Execution and message-log models — used for live monitoring and history."""
from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import JSON, DateTime, ForeignKey, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


def _uuid() -> str:
    return str(uuid.uuid4())


class Execution(Base):
    """One run of a workflow (or a single-agent invocation)."""

    __tablename__ = "executions"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=_uuid)
    workflow_id: Mapped[str | None] = mapped_column(
        String, ForeignKey("workflows.id"), nullable=True
    )
    agent_id: Mapped[str | None] = mapped_column(
        String, ForeignKey("agents.id"), nullable=True
    )
    trigger: Mapped[str] = mapped_column(String(60), default="manual")
    # 'manual' | 'telegram' | 'schedule' | 'agent_handoff'

    status: Mapped[str] = mapped_column(String(30), default="running")
    # 'running' | 'completed' | 'failed' | 'cancelled'

    input: Mapped[str] = mapped_column(Text, default="")
    output: Mapped[str] = mapped_column(Text, default="")
    error: Mapped[str | None] = mapped_column(Text, nullable=True)

    # token / cost tracking
    prompt_tokens: Mapped[int] = mapped_column(Integer, default=0)
    completion_tokens: Mapped[int] = mapped_column(Integer, default=0)
    estimated_cost_usd: Mapped[float] = mapped_column(default=0.0)

    started_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    finished_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class Message(Base):
    """Persisted message — covers both human↔agent and agent↔agent traffic."""

    __tablename__ = "messages"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=_uuid)
    execution_id: Mapped[str | None] = mapped_column(
        String, ForeignKey("executions.id"), nullable=True, index=True
    )
    # 'human', 'agent', 'system', 'tool'
    role: Mapped[str] = mapped_column(String(20), nullable=False)
    sender: Mapped[str] = mapped_column(String(120), default="")  # agent name or 'user'
    recipient: Mapped[str] = mapped_column(String(120), default="")  # for agent->agent
    channel: Mapped[str] = mapped_column(String(40), default="web")
    # web | telegram | system
    content: Mapped[str] = mapped_column(Text, nullable=False)
    extra: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    # extra carries: tool_name, tool_args, tokens, cost, etc.

    created_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), index=True
    )
