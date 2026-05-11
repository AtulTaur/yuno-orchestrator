"""Workflow model — a directed graph of agents with conditional edges and loops."""
from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import JSON, DateTime, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


def _uuid() -> str:
    return str(uuid.uuid4())


class Workflow(Base):
    """A workflow is a graph of agent nodes connected by edges.

    Graph format (stored as JSON):
      {
        "nodes": [
          {"id": "n1", "agent_id": "<uuid>", "label": "Researcher"},
          {"id": "n2", "agent_id": "<uuid>", "label": "Writer"}
        ],
        "edges": [
          {"from": "__start__", "to": "n1"},
          {"from": "n1", "to": "n2", "condition": "needs_writing"},
          {"from": "n2", "to": "n1", "condition": "needs_revision"},   # feedback loop
          {"from": "n2", "to": "__end__"}
        ],
        "entry": "n1"
      }

    Conditions are evaluated by a small expression evaluator against the shared
    workflow state — supports loops and branching.
    """

    __tablename__ = "workflows"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=_uuid)
    name: Mapped[str] = mapped_column(String(120), nullable=False, unique=True)
    description: Mapped[str] = mapped_column(Text, default="")
    graph: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    is_template: Mapped[bool] = mapped_column(default=False)

    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now()
    )
