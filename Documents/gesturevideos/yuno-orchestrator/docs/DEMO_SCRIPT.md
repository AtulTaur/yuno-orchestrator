# Demo recording script

This is the exact sequence to record. Aim for **~4–5 minutes total** — graders
have lots of submissions to watch. Use any screen recorder (Loom, OBS, QuickTime).

> Before you hit record:
> - `./scripts/setup.sh` ran cleanly
> - `.env` has `OPENAI_API_KEY` and `TELEGRAM_BOT_TOKEN`
> - `./scripts/dev.sh` is running, browser is on `http://localhost:5173`
> - Telegram app is open on your phone, chat with your bot is loaded
> - Have a side-by-side window layout: browser left, Telegram (or Telegram Web) right

---

## Scene 1 · Tour the UI (40 s)

1. Land on the **Agents** tab.
2. Click into one of the seeded agents (e.g. **Concierge**).
3. Voice over while scrolling:
   > "Each agent has six configuration dimensions: identity, behaviour,
   > tools, operations, memory, and guardrails. Everything is editable
   > in the UI and persisted to the DB."
4. Click **Workflows** in the sidebar — show the two seeded templates exist.

## Scene 2 · Build a workflow visually (60 s)

1. **Workflows → New**.
2. Drag two agents from the palette onto the canvas — say **Researcher** and **Writer**.
3. Click Researcher's bottom handle → drag to Writer's top handle.
4. When prompted for a condition, leave blank (always). Save.
5. Voice:
   > "This is the visual builder. Conditional edges are evaluated against
   > flags the agents emit at the end of their turn — that's how feedback
   > loops work. The Research-to-Article template uses the same pattern
   > with `quality.approved == true` to exit the loop."

## Scene 3 · Run a workflow with live monitor (90 s)

1. Open **Live Monitor** in a *second* browser tab so it's visible.
2. Back to Workflows: open the **Research → Article (with feedback loop)** template.
3. Hit **Run** with input:  
   > `Write a 200-word explainer on retrieval-augmented generation, aimed at engineering managers.`
4. Switch to the Live Monitor tab. Narrate as events stream:
   > "We're seeing `node.entered`, `tool.call`, `tool.result`, and
   > `agent.message` events live over WebSocket. Token counts and cost
   > are tracked per execution."
5. Wait for the workflow to finish. Click into the execution to show the full message log.

## Scene 4 · Talk to the agent through Telegram (60 s)

1. Switch to your phone (or Telegram Web).
2. Send your bot a message:
   > `What's the weather like to architect a microservice today? Also, what's 17 * 234?`
3. Show the bot replying — narrating that this is the **same runtime, same
   agent record, same persistence layer** as the web UI.
4. Switch back to the laptop, open the **Chat** tab.
5. Pick the same agent from the dropdown, send another message:
   > `Search the web for "best free monitoring tools 2026" and summarise.`
6. Voice:
   > "The Telegram channel and the in-browser chat both call
   > `/api/agents/{id}/run` — one runtime, one history."

## Scene 5 · Architecture closing card (30 s)

1. Click **Live Monitor** → show the running stats (executions, total tokens, cost).
2. Open the README in a split, scroll to the architecture diagram.
3. Voice:
   > "Three-layer separation: React UI, FastAPI orchestrator, LangGraph
   > runtime. Persistence is SQLAlchemy async over SQLite for zero-setup,
   > but swappable to Postgres via one env var. Inter-agent messaging is
   > asynchronous via an in-process event bus that the WebSocket subscribes
   > to. Production swap-in for the bus would be Redis pub/sub."

---

## Sample prompts that show the system off

| What it tests | Prompt |
| --- | --- |
| Tool use (calculator) | `What's 4827 × 3.14159, rounded to two decimals?` |
| Tool use (web search) | `Find me three recent papers on agent evaluation benchmarks.` |
| Tool use (fetch) | `Fetch https://example.com and summarise it in two sentences.` |
| Multi-step reasoning | `If our SaaS has 1,250 users at $29/mo and churn is 4%, what's our predicted MRR three months out?` |
| Workflow with loop | (input to Research → Article template) `An explainer on vector databases for non-technical PMs.` |
| Workflow with branching | (input to Support Triage) `Hi, I was charged twice for my October invoice and I'm furious.` |

## Things to mention in the live interview

- **Why LangGraph**: cyclic graphs (feedback loops are first-class), native
  async streaming, conditional edges, future-proof for human-in-the-loop
  checkpoints.
- **Why FastAPI + async SQLAlchemy**: LLM calls are I/O-bound; async-all-the-way
  prevents the WebSocket from stuttering when an agent is waiting on a tool.
- **Why SQLite default, Postgres-ready**: zero-setup for the reviewer; a
  one-line `DATABASE_URL` change moves to Postgres for production.
- **Why Telegram**: WhatsApp Business API needs verification + a real business;
  Slack needs a workspace install flow. Telegram via `@BotFather` is 60 seconds.
  The `app/channels/` folder is the seam — adding Slack is one new file with
  the same shape as `telegram.py`.
- **Trade-offs you'd flip in production**:
  - in-memory event bus → Redis pub/sub
  - polling Telegram → webhooks behind a proper public URL
  - flag-based router → LLM-as-judge router for fuzzy conditions
  - short-term-only memory → add a vector store (Chroma / pgvector) for long-term
