# Yuno Orchestrator

> **AI Engineer Hiring Challenge — Yuno AI Team**
> A platform for designing, deploying, and observing collaborative AI agents.

Build agents in a UI, wire them into visual workflows with conditional edges and
feedback loops, watch their reasoning and tool calls live, and reach any agent
from a real Telegram conversation. One runtime drives all surfaces.

---

## What's in the box

| Capability | Where it lives |
| --- | --- |
| Agent CRUD + 8 configuration dimensions (identity, behaviour, tools, schedule, channels, memory, guardrails, interaction rules) | `backend/app/models/agent.py`, `frontend/src/components/AgentsView.tsx` |
| Visual workflow builder with conditions and feedback loops (ReactFlow) | `frontend/src/components/WorkflowsView.tsx`, graph compiler in `backend/app/runtime/orchestrator.py` |
| Real LangGraph runtime — actually executes tools, not a mock | `backend/app/runtime/orchestrator.py`, `backend/app/runtime/tools.py` |
| Two pre-built workflow templates | `backend/app/seed.py` — *Research → Article (with feedback loop)*, *Support Triage* |
| External messaging channel (**Telegram**, long-polling, real bot) | `backend/app/channels/telegram.py` |
| Persisted message history visible in UI | `executions` + `messages` tables, **Chat** + **Live Monitor** tabs |
| Live monitoring — events, inter-agent messages, token/cost tracking, WebSocket | `backend/app/runtime/events.py`, `backend/app/api/ws.py`, `frontend/src/components/LiveMonitor.tsx` |
| Schedules (cron) | `backend/app/scheduler.py` (APScheduler) |
| Tests for critical paths | `backend/tests/` |

---

## Architecture

```
┌──────────────────────────────────────────────────────────────────────┐
│                         React + Vite + TypeScript                    │
│   AgentsView · WorkflowsView (ReactFlow) · LiveMonitor · ChatView    │
└──────────┬───────────────────────────────────────────────────┬───────┘
           │ REST                                              │ WebSocket
           ▼                                                   ▼
┌──────────────────────────────────────────────────────────────────────┐
│                            FastAPI                                   │
│   /api/agents · /api/workflows · /api/executions · /ws/live          │
└──────────┬─────────────────────────────────┬──────────┬──────────────┘
           │                                 │          │
           ▼                                 ▼          ▼
┌─────────────────────┐  ┌──────────────────────┐  ┌────────────────────┐
│  Runtime (LangGraph)│  │  Persistence         │  │  Channels          │
│  ─ create_react_    │  │  SQLAlchemy async    │  │  Telegram          │
│    agent per node   │  │  + SQLite (Postgres- │  │  (long-polling)    │
│  ─ StateGraph       │◄─┤   ready via env)    │  │  → /api/agents/    │
│    compiled from    │  │  agents · workflows  │  │     {id}/run       │
│    workflow JSON    │  │  executions · messages│ │                    │
│  ─ conditional edges│  │                      │  │  app/channels/     │
│    on flags         │  │                      │  │  is the seam for   │
│  ─ EventBus         │  │                      │  │  Slack/WhatsApp    │
│    pub/sub          │──┘                      │  │                    │
└─────────────────────┘                         │  └────────────────────┘
           │                                    │
           └────── publishes events ────────────┘
                   (consumed by /ws/live)
```

**Three layers, clean seams.** The UI never imports runtime code. The runtime
never imports HTTP code. The channels never know about LangGraph — they call
the same `/api/agents/{id}/run` endpoint as the browser.

### Request lifecycle for one workflow run

1. UI `POST /api/workflows/{id}/run` with input text.
2. API creates an `executions` row and returns its id.
3. Orchestrator compiles the workflow JSON into a LangGraph `StateGraph`:
   each node binds an agent → `create_react_agent`, edges become conditional
   routes that evaluate against state flags.
4. Each node, on completion, persists a `messages` row and publishes an event
   (`node.entered`, `agent.message`, `tool.call`, `tool.result`) on the
   in-process EventBus.
5. The `/ws/live` WebSocket subscribes to the bus and streams events to every
   open Live Monitor tab.
6. When the graph terminates the execution row is marked `completed` with
   token totals and an estimated USD cost.

---

## Quickstart

You need: **Python 3.11+**, **Node 18+**, an **OpenAI API key** (Anthropic also
supported), and optionally a **Telegram bot token** (60 seconds via
`@BotFather`).

```bash
git clone <this-repo> yuno-orchestrator
cd yuno-orchestrator

./scripts/setup.sh         # creates .venv, installs deps, seeds DB

# Edit .env — paste your OPENAI_API_KEY (and TELEGRAM_BOT_TOKEN if demoing it)
$EDITOR .env

./scripts/dev.sh           # backend :8000  +  frontend :5173

# open http://localhost:5173
```

`make setup` / `make dev` / `make test` are aliases.

### Running with Docker (alternative)

```bash
docker compose up --build
# UI + API both on http://localhost:8000
```

### Getting a Telegram bot token

1. Open Telegram, search **@BotFather**.
2. `/newbot` → pick a name and username.
3. Paste the token into `.env` as `TELEGRAM_BOT_TOKEN`.
4. Restart `./scripts/dev.sh`. The bot polls automatically — no public URL,
   no webhook setup.
5. Open the **Agents** tab, edit any agent, tick the `telegram` channel, save.
6. Send your bot a message.

---

## Choices and why

### Runtime: **LangGraph**
- **Cyclic graphs** are first-class — feedback loops (writer → critic → writer)
  are an edge, not a contortion. CrewAI is process-oriented and assumes a
  finite plan; AutoGen handles loops via group chat which is harder to bound.
- **Native async streaming** of intermediate steps — every tool call and node
  transition is a yieldable event, which is exactly what the live monitor
  needs. We tap this stream and forward to a WebSocket.
- **Conditional edges**: routing functions get the full state, so flag-based
  routing (today) or LLM-as-judge routing (a one-line swap tomorrow) both fit.
- **Future-proof**: built-in checkpointing slots in for human-in-the-loop
  pause/resume — a likely next requirement for a platform like this.

### Language: **Python (backend)**
- The agent ecosystem (LangGraph, LangChain tool primitives, OpenAI/Anthropic
  SDKs, MCP libraries) is Python-first. Going TS would mean reimplementing
  abstractions or running both. Not worth it for a take-home.
- FastAPI + async SQLAlchemy match LLM I/O patterns: nearly every wait is
  network. Async-all-the-way means the WebSocket doesn't stutter while one
  agent waits on a tool.

### Frontend: **React + Vite + TypeScript + Tailwind + ReactFlow**
- ReactFlow is the dominant choice for graph editors and gives us nodes,
  edges, dragging, and minimap for free. Building this from scratch with
  raw SVG would burn a day.
- TypeScript catches schema drift between API and UI early.

### Persistence: **SQLite default, Postgres-ready**
- Zero setup for reviewers — the database is one file.
- One env var (`DATABASE_URL`) flips to Postgres. The model layer is
  database-agnostic SQLAlchemy.

### Messaging channel: **Telegram**
- WhatsApp Business API requires a verified business and a Meta review.
- Slack works but needs an app install dance into a workspace.
- Telegram via `@BotFather` works in 60 seconds and supports both polling
  (zero infra) and webhooks. We chose polling so the demo runs entirely on
  `localhost`.
- The seam for adding Slack is `app/channels/slack.py` with the same shape
  as `telegram.py`.

---

## Adding a new tool

1. Open `backend/app/runtime/tools.py`.
2. Decorate a function with `@register_tool("your_tool_name", "description")`.
3. The function must take typed arguments and return a string (or anything
   JSON-serialisable).
4. The tool is now selectable in the **Agents → Tools** checkbox list and
   will be bound to any agent that enables it.

```python
@register_tool("translate", "Translate text between languages.")
def translate(text: str, target_language: str) -> str:
    ...
    return translated
```

## Adding a new messaging channel

1. Add `backend/app/channels/<name>.py` exposing `start(loop)` /
   `stop(loop)` coroutines, mirroring `telegram.py`.
2. Wire it into `backend/app/main.py`'s lifespan.
3. Add the channel name to the `channels` array on agents that should be
   reachable through it. The UI picks it up automatically.

## Adding a new workflow template

Either:
- **Visually**: build it in the UI and tick "Save as template", or
- **Code**: extend `backend/app/seed.py` with a new graph dict. Run
  `make seed` to (re)load.

---

## Tests

```bash
make test    # pytest -q
```

Covered:
- Agent CRUD round-trip and tool validation (`tests/test_agents.py`)
- Workflow graph validation, sentinel handling, run dispatch
  (`tests/test_workflows.py`)
- Message persistence and event-bus pub/sub
  (`tests/test_messages.py`)

The orchestrator's LLM call is patched out so tests run offline and
deterministically.

---

## Known trade-offs

| Decision | What we'd do for production |
| --- | --- |
| In-memory event bus | Redis pub/sub — survives restarts, multi-worker safe |
| Polling Telegram | Webhooks behind a real public URL |
| Flag-based conditional routing | LLM-as-judge router for fuzzy conditions |
| Short-term memory only (last N messages) | Add Chroma / pgvector for long-term recall |
| `delegate_to_agent` is a stub registered as a tool | Wire to a real handoff edge in the graph compiler |
| Single-process scheduler (APScheduler in-memory) | APScheduler with the `SQLAlchemyJobStore`, or move to a queue |
| OpenAI cost table is hardcoded per model | Pull from a config service / refresh on boot |

These are deliberate scope cuts for a 3-day build, not unknowns.

---

## Repo layout

```
yuno-orchestrator/
├── backend/
│   ├── app/
│   │   ├── api/            # FastAPI routers (agents, workflows, executions, ws)
│   │   ├── channels/       # Telegram (extension point for Slack/WA)
│   │   ├── core/           # config + async DB session
│   │   ├── models/         # SQLAlchemy models
│   │   ├── runtime/        # LangGraph orchestrator, tools, events, pricing
│   │   ├── main.py         # FastAPI app + lifespan
│   │   ├── scheduler.py    # APScheduler integration
│   │   ├── schemas.py      # Pydantic API contracts
│   │   └── seed.py         # 6 agents + 2 workflow templates
│   ├── tests/
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── components/     # AgentsView, WorkflowsView, LiveMonitor, ChatView
│   │   ├── lib/api.ts      # typed API client
│   │   └── App.tsx
│   └── package.json
├── docs/
│   └── DEMO_SCRIPT.md      # exact recording steps
├── scripts/
│   ├── setup.sh
│   └── dev.sh
├── docker-compose.yml      # optional containerised path
├── Dockerfile
├── Makefile
├── .env.example
└── README.md
```

---

## Demo

See `docs/DEMO_SCRIPT.md` for the exact recording sequence and sample prompts.
