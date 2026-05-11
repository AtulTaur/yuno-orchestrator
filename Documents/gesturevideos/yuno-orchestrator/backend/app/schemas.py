"""Pydantic schemas for the API layer."""
from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


# -------- Agent --------

class AgentBase(BaseModel):
    name: str
    role: str
    description: str = ""
    system_prompt: str
    model: str = "gpt-4o-mini"
    temperature: float = 0.7
    tools: list[str] = Field(default_factory=list)
    schedule: str | None = None
    channels: list[str] = Field(default_factory=list)
    memory_config: dict[str, Any] = Field(
        default_factory=lambda: {"window": 10, "summarize_after": 20, "long_term": False}
    )
    guardrails: dict[str, Any] = Field(
        default_factory=lambda: {
            "max_tokens": 2000, "max_iters": 8,
            "banned_topics": [], "allowed_topics": [],
        }
    )
    interaction_rules: dict[str, Any] = Field(
        default_factory=lambda: {
            "tone": "professional", "verbosity": "concise",
            "ask_clarifying_questions": True, "delegate_unknown_tasks": True,
        }
    )


class AgentCreate(AgentBase):
    pass


class AgentUpdate(BaseModel):
    name: str | None = None
    role: str | None = None
    description: str | None = None
    system_prompt: str | None = None
    model: str | None = None
    temperature: float | None = None
    tools: list[str] | None = None
    schedule: str | None = None
    channels: list[str] | None = None
    memory_config: dict[str, Any] | None = None
    guardrails: dict[str, Any] | None = None
    interaction_rules: dict[str, Any] | None = None


class AgentRead(AgentBase):
    id: str
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


# -------- Workflow --------

class WorkflowGraph(BaseModel):
    nodes: list[dict[str, Any]]
    edges: list[dict[str, Any]]
    entry: str | None = None


class WorkflowBase(BaseModel):
    name: str
    description: str = ""
    graph: dict[str, Any]
    is_template: bool = False


class WorkflowCreate(WorkflowBase):
    pass


class WorkflowUpdate(BaseModel):
    name: str | None = None
    description: str | None = None
    graph: dict[str, Any] | None = None
    is_template: bool | None = None


class WorkflowRead(WorkflowBase):
    id: str
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


# -------- Execution --------

class ExecutionRead(BaseModel):
    id: str
    workflow_id: str | None
    agent_id: str | None
    trigger: str
    status: str
    input: str
    output: str
    error: str | None
    prompt_tokens: int
    completion_tokens: int
    estimated_cost_usd: float
    started_at: datetime
    finished_at: datetime | None

    class Config:
        from_attributes = True


class MessageRead(BaseModel):
    id: str
    execution_id: str | None
    role: str
    sender: str
    recipient: str
    channel: str
    content: str
    extra: dict[str, Any]
    created_at: datetime

    class Config:
        from_attributes = True


# -------- Run requests --------

class RunAgentRequest(BaseModel):
    input: str
    channel: str = "web"


class RunWorkflowRequest(BaseModel):
    input: str
    channel: str = "web"
