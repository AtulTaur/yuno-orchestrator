"""Agent model — the core entity. Each agent is a configurable LLM-powered worker."""
from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import JSON, DateTime, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


def _uuid() -> str:
    return str(uuid.uuid4())


class Agent(Base):
    """A configurable AI agent.

    The configuration covers all required dimensions:
      - Identity:  name, role, description
      - Behaviour: system_prompt, model, temperature
      - Capability: tools (list of registered tool names)
      - Operations: schedule (cron string or null), channels (list)
      - Memory:    memory_config (window size, summarization, vector store ref)
      - Limits:    guardrails (max_tokens, max_iters, allowed_topics, banned_topics)
      - Rules:     interaction_rules (how it talks to humans / other agents)
    """

    __tablename__ = "agents"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=_uuid)
    name: Mapped[str] = mapped_column(String(120), nullable=False, unique=True)
    role: Mapped[str] = mapped_column(String(120), nullable=False)
    description: Mapped[str] = mapped_column(Text, default="")

    # Behaviour
    system_prompt: Mapped[str] = mapped_column(Text, nullable=False)
    model: Mapped[str] = mapped_column(String(80), default="gpt-4o-mini")
    temperature: Mapped[float] = mapped_column(default=0.7)

    # Capability — list of tool names from the tool registry
    tools: Mapped[list[str]] = mapped_column(JSON, default=list)

    # Operations
    schedule: Mapped[str | None] = mapped_column(String(120), nullable=True)
    channels: Mapped[list[str]] = mapped_column(JSON, default=list)  # ['telegram', 'web']

    # Memory: { "window": 10, "summarize_after": 20, "long_term": false }
    memory_config: Mapped[dict[str, Any]] = mapped_column(
        JSON,
        default=lambda: {"window": 10, "summarize_after": 20, "long_term": False},
    )

    # Guardrails: { "max_tokens": 2000, "max_iters": 8, "banned_topics": [], "allowed_topics": [] }
    guardrails: Mapped[dict[str, Any]] = mapped_column(
        JSON,
        default=lambda: {"max_tokens": 2000, "max_iters": 8, "banned_topics": [], "allowed_topics": []},
    )

    # Interaction rules — how this agent collaborates
    interaction_rules: Mapped[dict[str, Any]] = mapped_column(
        JSON,
        default=lambda: {
            "tone": "professional",
            "verbosity": "concise",
            "ask_clarifying_questions": True,
            "delegate_unknown_tasks": True,
        },
    )

    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now()
    )

    def __repr__(self) -> str:
        return f"<Agent {self.name} ({self.role})>"
