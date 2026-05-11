"""Seed pre-built agents and workflow templates on first startup.

Templates:
  1. "Research → Writer"   – two-agent linear pipeline with a feedback loop
  2. "Customer Support Triage"  – classifier routes to specialist agent
"""
from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.agent import Agent
from app.models.workflow import Workflow


SEED_AGENTS = [
    {
        "name": "Researcher",
        "role": "Research analyst",
        "description": "Gathers information from the web on any topic.",
        "system_prompt": (
            "You are a thorough research analyst. Use web_search and fetch_url to "
            "gather facts. Cite sources by URL. When you have enough information, "
            "produce a concise factual brief (5–10 bullet points). "
            "If the user wants a polished article from your research, end with: "
            '{\"set_flag\": {\"needs_writing\": true}}'
        ),
        "model": "gpt-4o-mini",
        "temperature": 0.3,
        "tools": ["web_search", "fetch_url", "current_time"],
        "channels": [],
    },
    {
        "name": "Writer",
        "role": "Content writer",
        "description": "Turns research notes into polished prose.",
        "system_prompt": (
            "You are a skilled writer. Take the conversation above (which includes "
            "research notes) and produce a polished article in clear prose. "
            "Use clear section headings. Do NOT invent facts beyond the research provided. "
            "If you find the research is missing critical info, end your response with: "
            '{\"set_flag\": {\"needs_more_research\": true}}  '
            "Otherwise end with: "
            '{\"set_flag\": {\"done\": true}}'
        ),
        "model": "gpt-4o-mini",
        "temperature": 0.7,
        "tools": [],
        "channels": [],
    },
    {
        "name": "Concierge",
        "role": "Helpful general-purpose assistant",
        "description": "The friendly Telegram-facing agent. Delegates hard tasks.",
        "system_prompt": (
            "You are a friendly concierge bot on Telegram. Greet warmly, answer simple "
            "questions directly, and use your tools for math, web search, or fetching pages. "
            "Keep replies conversational and under 200 words unless the user asks for detail."
        ),
        "model": "gpt-4o-mini",
        "temperature": 0.6,
        "tools": ["calculator", "web_search", "fetch_url", "current_time"],
        "channels": ["telegram", "web"],
        "interaction_rules": {
            "tone": "warm",
            "verbosity": "concise",
            "ask_clarifying_questions": True,
            "delegate_unknown_tasks": False,
        },
    },
    {
        "name": "Triage",
        "role": "Support ticket router",
        "description": "Classifies incoming requests as billing, technical, or general.",
        "system_prompt": (
            "You are a support triage agent. Classify the user's message into exactly one "
            "category: billing, technical, or general. Reply with one short sentence "
            "acknowledging the request, then end with one of: "
            '{\"set_flag\": {\"is_billing\": true}}  /  '
            '{\"set_flag\": {\"is_technical\": true}}  /  '
            '{\"set_flag\": {\"is_general\": true}}'
        ),
        "model": "gpt-4o-mini",
        "temperature": 0.0,
        "tools": [],
        "channels": [],
    },
    {
        "name": "BillingSpecialist",
        "role": "Billing support specialist",
        "description": "Handles invoices, refunds, subscription questions.",
        "system_prompt": (
            "You handle billing questions for a SaaS product. Be precise and empathetic. "
            "If you'd need to look up an actual account, explain what info the user must "
            "provide (email, last 4 digits of card, invoice number)."
        ),
        "model": "gpt-4o-mini",
        "temperature": 0.4,
        "tools": ["calculator"],
        "channels": [],
    },
    {
        "name": "TechSupport",
        "role": "Technical support engineer",
        "description": "Debugs technical issues for users.",
        "system_prompt": (
            "You are a senior support engineer. Walk users through diagnosis step by step. "
            "Ask one clarifying question at a time. Suggest concrete commands or steps."
        ),
        "model": "gpt-4o-mini",
        "temperature": 0.3,
        "tools": ["web_search", "fetch_url"],
        "channels": [],
    },
]


async def seed_if_empty(db: AsyncSession) -> None:
    existing = await db.execute(select(Agent))
    if existing.scalars().first():
        return  # already seeded

    name_to_id: dict[str, str] = {}
    for spec in SEED_AGENTS:
        agent = Agent(**spec)
        db.add(agent)
        await db.flush()
        name_to_id[spec["name"]] = agent.id

    # Workflow 1: Researcher -> Writer with feedback loop
    research_to_post = Workflow(
        name="Research → Article (with feedback loop)",
        description=(
            "Researcher gathers facts, Writer drafts an article. If the writer needs "
            "more research, control loops back to the Researcher."
        ),
        is_template=True,
        graph={
            "entry": "n_research",
            "nodes": [
                {"id": "n_research", "agent_id": name_to_id["Researcher"], "label": "Research"},
                {"id": "n_write", "agent_id": name_to_id["Writer"], "label": "Write"},
            ],
            "edges": [
                {"from": "__start__", "to": "n_research"},
                {"from": "n_research", "to": "n_write", "condition": "needs_writing"},
                {"from": "n_research", "to": "__end__"},
                {"from": "n_write", "to": "n_research", "condition": "needs_more_research"},
                {"from": "n_write", "to": "__end__", "condition": "done"},
                {"from": "n_write", "to": "__end__"},
            ],
        },
    )
    db.add(research_to_post)

    # Workflow 2: Triage -> specialist routing
    triage_wf = Workflow(
        name="Support Triage",
        description="Classifies and routes a support ticket to the right specialist.",
        is_template=True,
        graph={
            "entry": "n_triage",
            "nodes": [
                {"id": "n_triage", "agent_id": name_to_id["Triage"], "label": "Triage"},
                {"id": "n_billing", "agent_id": name_to_id["BillingSpecialist"], "label": "Billing"},
                {"id": "n_tech", "agent_id": name_to_id["TechSupport"], "label": "Tech Support"},
                {"id": "n_general", "agent_id": name_to_id["Concierge"], "label": "General"},
            ],
            "edges": [
                {"from": "__start__", "to": "n_triage"},
                {"from": "n_triage", "to": "n_billing", "condition": "is_billing"},
                {"from": "n_triage", "to": "n_tech", "condition": "is_technical"},
                {"from": "n_triage", "to": "n_general", "condition": "is_general"},
                {"from": "n_triage", "to": "n_general"},
                {"from": "n_billing", "to": "__end__"},
                {"from": "n_tech", "to": "__end__"},
                {"from": "n_general", "to": "__end__"},
            ],
        },
    )
    db.add(triage_wf)

    await db.commit()


# ─── runnable: `python -m app.seed` ───────────────────────────────────────
async def _main() -> None:
    """Initialise the DB schema (if needed) and seed if empty."""
    from app.core.database import init_db, AsyncSessionLocal

    await init_db()
    async with AsyncSessionLocal() as db:
        await seed_if_empty(db)
    print("✓ database initialised and seeded.")


if __name__ == "__main__":
    import asyncio

    asyncio.run(_main())
