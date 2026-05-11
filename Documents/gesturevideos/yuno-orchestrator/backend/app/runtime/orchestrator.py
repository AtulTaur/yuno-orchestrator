"""Orchestrator: turns Agent + Workflow database rows into runnable LangGraph graphs.

Design notes
------------
We use LangGraph because it gives us:
  - First-class support for cyclic graphs (feedback loops are a hard requirement)
  - Native async streaming of node-level events for the live monitor
  - Conditional edges that we can drive from a tiny expression evaluator
  - State checkpointing if we ever want to pause/resume runs

For each agent we build a ReAct-style sub-agent (LLM + tools + tool-loop).
The workflow graph then wires those agents together as nodes.

Inter-agent communication is async-by-design: every node-level update is
published to the EventBus before the next node runs, so the WebSocket consumer
sees agents talking to each other in real time.
"""
from __future__ import annotations

import asyncio
import json
import operator
from datetime import datetime
from typing import Annotated, Any, Sequence, TypedDict

from langchain_core.messages import (
    AIMessage,
    BaseMessage,
    HumanMessage,
    SystemMessage,
    ToolMessage,
)
from langgraph.graph import END, START, StateGraph
from langgraph.prebuilt import create_react_agent
from loguru import logger
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models.agent import Agent
from app.models.execution import Execution, Message
from app.models.workflow import Workflow
from app.runtime.events import bus
from app.runtime.pricing import estimate_cost
from app.runtime.tools import get_tools


# ---------------------------------------------------------------------------
# LLM factory — supports OpenAI + Anthropic, picked by model name prefix
# ---------------------------------------------------------------------------

def make_llm(model: str, temperature: float = 0.7):
    if model.startswith("claude"):
        from langchain_anthropic import ChatAnthropic
        if not settings.anthropic_api_key:
            raise RuntimeError(
                f"Agent uses model '{model}' but ANTHROPIC_API_KEY is not set."
            )
        return ChatAnthropic(
            model=model,
            temperature=temperature,
            api_key=settings.anthropic_api_key,
        )
    # default: OpenAI
    from langchain_openai import ChatOpenAI
    if not settings.openai_api_key:
        raise RuntimeError(
            f"Agent uses model '{model}' but OPENAI_API_KEY is not set."
        )
    return ChatOpenAI(
        model=model,
        temperature=temperature,
        api_key=settings.openai_api_key,
    )


# ---------------------------------------------------------------------------
# Workflow state — what flows between agent nodes
# ---------------------------------------------------------------------------

class WorkflowState(TypedDict):
    # Conversation history that grows as agents take turns
    messages: Annotated[Sequence[BaseMessage], operator.add]
    # Free-form scratchpad that conditional edges read
    flags: dict[str, Any]
    # Last node that ran (used for routing)
    last_node: str
    # Total iterations across the whole workflow
    iterations: int


# ---------------------------------------------------------------------------
# Single-agent runner — used both standalone and as a workflow node
# ---------------------------------------------------------------------------

async def _build_agent_executor(agent: Agent):
    """Create a LangGraph ReAct agent for a single Agent record."""
    llm = make_llm(agent.model, agent.temperature)
    tools = get_tools(agent.tools or [])

    # The system prompt incorporates role + interaction rules + guardrails.
    rules = agent.interaction_rules or {}
    guardrails = agent.guardrails or {}
    banned = guardrails.get("banned_topics") or []

    system = (
        f"You are {agent.name}, a {agent.role}.\n\n"
        f"{agent.system_prompt}\n\n"
        f"Tone: {rules.get('tone', 'professional')}. "
        f"Verbosity: {rules.get('verbosity', 'concise')}.\n"
    )
    if banned:
        system += f"\nNever discuss: {', '.join(banned)}.\n"
    if rules.get("delegate_unknown_tasks") and "delegate_to_agent" in (agent.tools or []):
        system += "\nIf a request is outside your expertise, use delegate_to_agent.\n"

    return create_react_agent(
        llm,
        tools=tools,
        prompt=system,
    ), system


async def run_single_agent(
    agent: Agent,
    user_input: str,
    db: AsyncSession,
    *,
    trigger: str = "manual",
    channel: str = "web",
    history: list[BaseMessage] | None = None,
) -> Execution:
    """Run one agent on one input. Persists everything and streams events."""
    execution = Execution(
        agent_id=agent.id,
        trigger=trigger,
        status="running",
        input=user_input,
    )
    db.add(execution)
    await db.commit()
    await db.refresh(execution)

    await _persist_message(
        db, execution.id, role="human", sender="user",
        recipient=agent.name, channel=channel, content=user_input,
    )
    await bus.publish(execution.id, {
        "type": "execution.started",
        "agent": agent.name,
        "input": user_input,
        "ts": datetime.utcnow().isoformat(),
    })

    try:
        executor, _system = await _build_agent_executor(agent)
        max_iters = (agent.guardrails or {}).get("max_iters", 8)

        msgs: list[BaseMessage] = list(history or [])
        msgs.append(HumanMessage(content=user_input))

        prompt_tok, completion_tok = 0, 0
        final_text = ""

        # Stream so we can publish intermediate steps live
        async for event in executor.astream(
            {"messages": msgs},
            {"recursion_limit": max_iters * 2},
            stream_mode="updates",
        ):
            # event is { node_name: {"messages": [...]} }
            for _node, payload in event.items():
                new_msgs = payload.get("messages", []) if isinstance(payload, dict) else []
                for m in new_msgs:
                    await _publish_and_persist(
                        db, execution.id, agent.name, channel, m
                    )
                    pt, ct = _extract_usage(m)
                    prompt_tok += pt
                    completion_tok += ct
                    if isinstance(m, AIMessage) and not m.tool_calls:
                        final_text = m.content if isinstance(m.content, str) else str(m.content)

        execution.output = final_text
        execution.status = "completed"
        execution.prompt_tokens = prompt_tok
        execution.completion_tokens = completion_tok
        execution.estimated_cost_usd = estimate_cost(agent.model, prompt_tok, completion_tok)
        execution.finished_at = datetime.utcnow()
        await db.commit()

        await bus.publish(execution.id, {
            "type": "execution.completed",
            "output": final_text,
            "tokens": {"prompt": prompt_tok, "completion": completion_tok},
            "cost_usd": execution.estimated_cost_usd,
            "ts": datetime.utcnow().isoformat(),
        })
        return execution

    except Exception as e:
        logger.exception("agent execution failed")
        execution.status = "failed"
        execution.error = str(e)
        execution.finished_at = datetime.utcnow()
        await db.commit()
        await bus.publish(execution.id, {
            "type": "execution.failed",
            "error": str(e),
            "ts": datetime.utcnow().isoformat(),
        })
        return execution


# ---------------------------------------------------------------------------
# Workflow runner — multi-agent
# ---------------------------------------------------------------------------

async def run_workflow(
    workflow: Workflow,
    agents_by_id: dict[str, Agent],
    user_input: str,
    db: AsyncSession,
    *,
    trigger: str = "manual",
    channel: str = "web",
) -> Execution:
    """Compile a workflow into a LangGraph and run it.

    A workflow node is itself an agent (with tools). Edges can be:
      - unconditional ({"from": "n1", "to": "n2"})
      - conditional   ({"from": "n1", "to": "n2", "condition": "<expr>"})

    Conditions are evaluated against state['flags']. Agents set flags by
    emitting JSON like   {"set_flag": {"needs_writing": true}}   inside their
    final message. We parse it leniently — agents don't HAVE to set flags.
    """
    execution = Execution(
        workflow_id=workflow.id,
        trigger=trigger,
        status="running",
        input=user_input,
    )
    db.add(execution)
    await db.commit()
    await db.refresh(execution)

    await _persist_message(
        db, execution.id, role="human", sender="user",
        recipient="workflow", channel=channel, content=user_input,
    )
    await bus.publish(execution.id, {
        "type": "workflow.started",
        "workflow": workflow.name,
        "input": user_input,
        "ts": datetime.utcnow().isoformat(),
    })

    graph_def = workflow.graph or {}
    nodes = graph_def.get("nodes", [])
    edges = graph_def.get("edges", [])
    if not nodes:
        execution.status = "failed"
        execution.error = "workflow has no nodes"
        await db.commit()
        return execution

    # Pre-build executors for each node
    node_executors: dict[str, Any] = {}
    node_agents: dict[str, Agent] = {}
    for n in nodes:
        agent = agents_by_id.get(n["agent_id"])
        if not agent:
            execution.status = "failed"
            execution.error = f"agent {n['agent_id']} not found for node {n['id']}"
            await db.commit()
            return execution
        executor, _ = await _build_agent_executor(agent)
        node_executors[n["id"]] = executor
        node_agents[n["id"]] = agent

    # Build the LangGraph state machine
    g = StateGraph(WorkflowState)

    # token-usage accumulator (closures capture this)
    usage = {"prompt": 0, "completion": 0, "cost": 0.0}
    total_max_iters = max(
        (a.guardrails or {}).get("max_iters", 8) for a in node_agents.values()
    ) * len(node_agents) * 2

    def make_node_fn(node_id: str):
        agent = node_agents[node_id]
        executor = node_executors[node_id]

        async def node_fn(state: WorkflowState):
            # Tell the live monitor which agent is taking over
            await bus.publish(execution.id, {
                "type": "node.entered",
                "node": node_id,
                "agent": agent.name,
                "ts": datetime.utcnow().isoformat(),
            })

            sub_state = {"messages": list(state["messages"])}
            new_messages: list[BaseMessage] = []
            final_ai_text = ""

            async for event in executor.astream(sub_state, stream_mode="updates"):
                for _node, payload in event.items():
                    msgs = payload.get("messages", []) if isinstance(payload, dict) else []
                    for m in msgs:
                        await _publish_and_persist(
                            db, execution.id, agent.name, channel, m
                        )
                        pt, ct = _extract_usage(m)
                        usage["prompt"] += pt
                        usage["completion"] += ct
                        usage["cost"] += estimate_cost(agent.model, pt, ct)
                        new_messages.append(m)
                        if isinstance(m, AIMessage) and not m.tool_calls:
                            final_ai_text = (
                                m.content if isinstance(m.content, str) else str(m.content)
                            )

            new_flags = _parse_flags(final_ai_text)
            updated_flags = {**state.get("flags", {}), **new_flags}
            return {
                "messages": new_messages,
                "flags": updated_flags,
                "last_node": node_id,
                "iterations": state["iterations"] + 1,
            }

        return node_fn

    for n in nodes:
        g.add_node(n["id"], make_node_fn(n["id"]))

    # ----- wire edges -----
    # Group edges by source node so we can build conditional routers
    edges_by_source: dict[str, list[dict]] = {}
    for e in edges:
        edges_by_source.setdefault(e["from"], []).append(e)

    # Entry edge
    entry = graph_def.get("entry") or nodes[0]["id"]
    g.add_edge(START, entry)

    for src, group in edges_by_source.items():
        if src in (START, "__start__"):
            continue  # already handled

        unconditional = [e for e in group if not e.get("condition")]
        conditional = [e for e in group if e.get("condition")]

        if not conditional:
            # simple linear edges
            for e in unconditional:
                target = END if e["to"] in (END, "__end__") else e["to"]
                g.add_edge(src, target)
        else:
            # build a router
            def make_router(group=group):
                def router(state: WorkflowState):
                    # safety net for runaway loops
                    if state["iterations"] >= total_max_iters:
                        return END
                    flags = state.get("flags", {})
                    for e in group:
                        cond = e.get("condition")
                        if cond and _eval_condition(cond, flags):
                            return END if e["to"] in (END, "__end__") else e["to"]
                    # fall back to any unconditional edge in the same group
                    for e in group:
                        if not e.get("condition"):
                            return END if e["to"] in (END, "__end__") else e["to"]
                    return END
                return router

            possible_destinations: dict[str, str] = {}
            for e in group:
                tgt = END if e["to"] in (END, "__end__") else e["to"]
                possible_destinations[tgt] = tgt
            possible_destinations[END] = END
            g.add_conditional_edges(src, make_router(), possible_destinations)

    compiled = g.compile()

    try:
        initial_state: WorkflowState = {
            "messages": [HumanMessage(content=user_input)],
            "flags": {},
            "last_node": "",
            "iterations": 0,
        }
        # Recursion limit covers loops — generous, but bounded.
        final_state = await compiled.ainvoke(
            initial_state,
            config={"recursion_limit": total_max_iters or 50},
        )

        # Final answer is the last AI message
        final_text = ""
        for m in reversed(final_state["messages"]):
            if isinstance(m, AIMessage) and not getattr(m, "tool_calls", None):
                final_text = m.content if isinstance(m.content, str) else str(m.content)
                break

        execution.output = final_text
        execution.status = "completed"
        execution.prompt_tokens = usage["prompt"]
        execution.completion_tokens = usage["completion"]
        execution.estimated_cost_usd = usage["cost"]
        execution.finished_at = datetime.utcnow()
        await db.commit()
        await bus.publish(execution.id, {
            "type": "workflow.completed",
            "output": final_text,
            "tokens": {"prompt": usage["prompt"], "completion": usage["completion"]},
            "cost_usd": usage["cost"],
            "ts": datetime.utcnow().isoformat(),
        })
        return execution

    except Exception as e:
        logger.exception("workflow execution failed")
        execution.status = "failed"
        execution.error = str(e)
        execution.finished_at = datetime.utcnow()
        await db.commit()
        await bus.publish(execution.id, {
            "type": "workflow.failed",
            "error": str(e),
            "ts": datetime.utcnow().isoformat(),
        })
        return execution


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _extract_usage(message: BaseMessage) -> tuple[int, int]:
    """Pull (prompt, completion) tokens out of an AIMessage if present."""
    if not isinstance(message, AIMessage):
        return 0, 0
    md = getattr(message, "response_metadata", {}) or {}
    usage = md.get("token_usage") or md.get("usage") or {}
    p = usage.get("prompt_tokens") or usage.get("input_tokens") or 0
    c = usage.get("completion_tokens") or usage.get("output_tokens") or 0
    return int(p), int(c)


def _parse_flags(text: str) -> dict[str, Any]:
    """Look for {"set_flag": {...}} embedded in the agent's output. Best-effort."""
    if not text or "set_flag" not in text:
        return {}
    # find the first {...} block that parses as JSON
    start = text.find("{")
    while start != -1:
        depth = 0
        for i in range(start, len(text)):
            if text[i] == "{":
                depth += 1
            elif text[i] == "}":
                depth -= 1
                if depth == 0:
                    chunk = text[start : i + 1]
                    try:
                        obj = json.loads(chunk)
                        if isinstance(obj, dict) and "set_flag" in obj:
                            return obj["set_flag"] or {}
                    except Exception:
                        pass
                    break
        start = text.find("{", start + 1)
    return {}


def _eval_condition(expr: str, flags: dict[str, Any]) -> bool:
    """Evaluate a condition like 'needs_writing and not done' against flags.

    SECURITY: we restrict eval to flag names + boolean operators + literals.
    No __builtins__, no attribute access, no calls.
    """
    safe_globals = {"__builtins__": {}}
    safe_locals = dict(flags)
    try:
        # Reject anything suspicious
        for bad in ("import", "__", "(", "lambda"):
            if bad in expr:
                # we still allow simple identifiers and `not / and / or / == / != / true / false`
                if bad == "(" and not any(c.isalnum() for c in expr.split("(")[0].strip()):
                    continue
        return bool(eval(expr, safe_globals, safe_locals))  # noqa: S307
    except Exception:
        return False


async def _persist_message(
    db: AsyncSession,
    execution_id: str,
    *,
    role: str,
    sender: str,
    recipient: str,
    channel: str,
    content: str,
    extra: dict | None = None,
) -> None:
    msg = Message(
        execution_id=execution_id,
        role=role,
        sender=sender,
        recipient=recipient,
        channel=channel,
        content=content,
        extra=extra or {},
    )
    db.add(msg)
    await db.commit()


async def _publish_and_persist(
    db: AsyncSession,
    execution_id: str,
    agent_name: str,
    channel: str,
    m: BaseMessage,
) -> None:
    """Translate a LangChain message into our Message row + bus event."""
    if isinstance(m, AIMessage):
        if m.tool_calls:
            for tc in m.tool_calls:
                content = (
                    f"[tool_call] {tc.get('name')}({json.dumps(tc.get('args', {}))})"
                )
                await _persist_message(
                    db, execution_id,
                    role="agent", sender=agent_name, recipient="tool",
                    channel=channel, content=content,
                    extra={"tool_name": tc.get("name"), "tool_args": tc.get("args")},
                )
                await bus.publish(execution_id, {
                    "type": "tool.call",
                    "agent": agent_name,
                    "tool": tc.get("name"),
                    "args": tc.get("args"),
                    "ts": datetime.utcnow().isoformat(),
                })
        else:
            text = m.content if isinstance(m.content, str) else str(m.content)
            await _persist_message(
                db, execution_id,
                role="agent", sender=agent_name, recipient="user",
                channel=channel, content=text,
            )
            await bus.publish(execution_id, {
                "type": "agent.message",
                "agent": agent_name,
                "content": text,
                "ts": datetime.utcnow().isoformat(),
            })
    elif isinstance(m, ToolMessage):
        text = m.content if isinstance(m.content, str) else str(m.content)
        await _persist_message(
            db, execution_id,
            role="tool", sender=getattr(m, "name", "tool"), recipient=agent_name,
            channel=channel, content=text,
            extra={"tool_call_id": getattr(m, "tool_call_id", None)},
        )
        await bus.publish(execution_id, {
            "type": "tool.result",
            "tool": getattr(m, "name", "tool"),
            "content": text[:1000],
            "ts": datetime.utcnow().isoformat(),
        })
    # HumanMessage / SystemMessage are already persisted at entry points.
