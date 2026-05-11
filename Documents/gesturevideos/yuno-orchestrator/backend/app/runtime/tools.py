"""Real, executable tools available to agents.

Tools are LangChain-compatible callables. Each is registered by name so agents
can opt-in to a subset via their `tools` config.
"""
from __future__ import annotations

import asyncio
import json
import math
from datetime import datetime
from typing import Callable, Dict

import httpx
from langchain_core.tools import StructuredTool
from pydantic import BaseModel, Field

from app.core.config import settings


# ---------- Calculator ----------

class CalcInput(BaseModel):
    expression: str = Field(..., description="A Python math expression, e.g. '2 + 2 * 3' or 'sqrt(144)'")


def _calc(expression: str) -> str:
    """Evaluate a math expression safely (only math functions + numbers)."""
    safe_names = {k: getattr(math, k) for k in dir(math) if not k.startswith("_")}
    safe_names.update({"abs": abs, "round": round, "min": min, "max": max})
    try:
        result = eval(expression, {"__builtins__": {}}, safe_names)
        return str(result)
    except Exception as e:
        return f"Error: {e}"


calculator_tool = StructuredTool.from_function(
    func=_calc,
    name="calculator",
    description="Evaluate a math expression. Use for any arithmetic.",
    args_schema=CalcInput,
)


# ---------- Web search ----------

class SearchInput(BaseModel):
    query: str = Field(..., description="Search query")
    num_results: int = Field(default=5, description="Number of results to return")


def _search_duckduckgo(query: str, num_results: int = 5) -> str:
    """Fallback search using duckduckgo-search (no API key)."""
    try:
        from duckduckgo_search import DDGS

        with DDGS() as ddgs:
            results = list(ddgs.text(query, max_results=num_results))
        if not results:
            return "No results found."
        return json.dumps(
            [{"title": r.get("title"), "url": r.get("href"), "snippet": r.get("body")} for r in results],
            indent=2,
        )
    except Exception as e:
        return f"Search failed: {e}"


def _search_tavily(query: str, num_results: int = 5) -> str:
    try:
        with httpx.Client(timeout=15.0) as client:
            r = client.post(
                "https://api.tavily.com/search",
                json={
                    "api_key": settings.tavily_api_key,
                    "query": query,
                    "max_results": num_results,
                },
            )
            r.raise_for_status()
            data = r.json()
        return json.dumps(data.get("results", []), indent=2)
    except Exception as e:
        return _search_duckduckgo(query, num_results)


def _web_search(query: str, num_results: int = 5) -> str:
    if settings.tavily_api_key:
        return _search_tavily(query, num_results)
    return _search_duckduckgo(query, num_results)


web_search_tool = StructuredTool.from_function(
    func=_web_search,
    name="web_search",
    description="Search the web. Returns a JSON list of {title, url, snippet}.",
    args_schema=SearchInput,
)


# ---------- HTTP fetch ----------

class FetchInput(BaseModel):
    url: str = Field(..., description="HTTPS URL to fetch")


def _fetch_url(url: str) -> str:
    try:
        with httpx.Client(timeout=15.0, follow_redirects=True) as client:
            r = client.get(url, headers={"User-Agent": "YunoAgent/1.0"})
            r.raise_for_status()
        from bs4 import BeautifulSoup

        soup = BeautifulSoup(r.text, "html.parser")
        for tag in soup(["script", "style", "nav", "footer"]):
            tag.decompose()
        text = soup.get_text(separator="\n", strip=True)
        # cap length so we don't blow the context window
        return text[:6000]
    except Exception as e:
        return f"Fetch failed: {e}"


fetch_tool = StructuredTool.from_function(
    func=_fetch_url,
    name="fetch_url",
    description="Fetch a webpage and return its text content (capped at 6000 chars).",
    args_schema=FetchInput,
)


# ---------- Current time ----------

def _now() -> str:
    return datetime.utcnow().isoformat() + "Z"


now_tool = StructuredTool.from_function(
    func=_now,
    name="current_time",
    description="Returns the current UTC time in ISO-8601 format.",
)


# ---------- Agent handoff (inter-agent messaging) ----------
# This is a *placeholder* tool — the orchestrator binds the real implementation
# at runtime so it has access to the workflow state. See orchestrator.py.

class HandoffInput(BaseModel):
    target_agent: str = Field(..., description="Name of the agent to delegate to")
    message: str = Field(..., description="The task or question to send")


def _handoff_stub(target_agent: str, message: str) -> str:
    return f"[Handoff to {target_agent}: {message}]  (executed by orchestrator)"


handoff_tool = StructuredTool.from_function(
    func=_handoff_stub,
    name="delegate_to_agent",
    description=(
        "Delegate a sub-task to another agent in the same workflow. "
        "Use when the task is outside your role/expertise."
    ),
    args_schema=HandoffInput,
)


# ---------- Registry ----------

TOOL_REGISTRY: Dict[str, StructuredTool] = {
    "calculator": calculator_tool,
    "web_search": web_search_tool,
    "fetch_url": fetch_tool,
    "current_time": now_tool,
    "delegate_to_agent": handoff_tool,
}


def get_tools(names: list[str]) -> list[StructuredTool]:
    """Look up tools by name. Unknown names are silently skipped (logged elsewhere)."""
    return [TOOL_REGISTRY[n] for n in names if n in TOOL_REGISTRY]


def list_tools() -> list[dict]:
    """For the UI to show what tools exist."""
    return [
        {"name": t.name, "description": t.description}
        for t in TOOL_REGISTRY.values()
    ]
