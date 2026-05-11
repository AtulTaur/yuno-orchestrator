"""Telegram channel.

Why Telegram?
  - Zero verification required (just talk to @BotFather, get a token)
  - Works fully local — long-polling means no public webhook needed
  - Same conceptual model as WhatsApp/Slack so swapping is straightforward

Each Telegram chat (= individual user DM) is mapped to a single agent. The
mapping rule is simple: the FIRST agent in the DB whose `channels` list
contains 'telegram' becomes the bot's responder. You can change this in
`pick_telegram_agent` if you want chat-id-based routing.
"""
from __future__ import annotations

import asyncio
from typing import Optional

from langchain_core.messages import AIMessage, HumanMessage
from loguru import logger
from sqlalchemy import select
from telegram import Update
from telegram.ext import (
    Application, ApplicationBuilder, CommandHandler, ContextTypes, MessageHandler, filters,
)

from app.core.config import settings
from app.core.database import AsyncSessionLocal
from app.models.agent import Agent
from app.models.execution import Message
from app.runtime.orchestrator import run_single_agent


_application: Optional[Application] = None
_bg_task: Optional[asyncio.Task] = None


async def pick_telegram_agent() -> Agent | None:
    """Find the active Telegram-enabled agent."""
    async with AsyncSessionLocal() as db:
        result = await db.execute(select(Agent))
        for a in result.scalars().all():
            if "telegram" in (a.channels or []):
                return a
    return None


async def _load_recent_history(agent_id: str, limit: int = 10) -> list:
    """Load the last few human/agent messages from THIS agent for short-term memory."""
    async with AsyncSessionLocal() as db:
        result = await db.execute(
            select(Message)
            .where(Message.channel == "telegram")
            .order_by(Message.created_at.desc())
            .limit(limit)
        )
        rows = list(reversed(result.scalars().all()))
    out = []
    for r in rows:
        if r.role == "human":
            out.append(HumanMessage(content=r.content))
        elif r.role == "agent":
            out.append(AIMessage(content=r.content))
    return out


async def on_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not update.message or not update.message.text:
        return
    user_text = update.message.text
    chat_id = update.effective_chat.id

    agent = await pick_telegram_agent()
    if not agent:
        await update.message.reply_text(
            "No agent is currently bound to Telegram. "
            "Open the dashboard and add 'telegram' to an agent's channels."
        )
        return

    await context.bot.send_chat_action(chat_id=chat_id, action="typing")

    history = await _load_recent_history(agent.id)
    async with AsyncSessionLocal() as db:
        execution = await run_single_agent(
            agent, user_text, db,
            trigger="telegram", channel="telegram",
            history=history,
        )

    reply = execution.output or "(empty response)"
    if execution.status == "failed":
        reply = f"⚠️ Error: {execution.error}"

    # Telegram caps single messages at 4096 chars
    for chunk_start in range(0, len(reply), 4000):
        await update.message.reply_text(reply[chunk_start:chunk_start + 4000])


async def on_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    agent = await pick_telegram_agent()
    name = agent.name if agent else "no active agent"
    await update.message.reply_text(
        f"Hello! You're talking to: {name}\n"
        "Send me a message and I'll respond. /help for commands."
    )


async def on_help(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "/start  – greeting\n"
        "/help   – this message\n"
        "Anything else  – sent to the active agent"
    )


def build_application() -> Application | None:
    if not settings.telegram_bot_token:
        return None
    app = ApplicationBuilder().token(settings.telegram_bot_token).build()
    app.add_handler(CommandHandler("start", on_start))
    app.add_handler(CommandHandler("help", on_help))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, on_message))
    return app


async def start_telegram() -> None:
    """Start the long-polling Telegram client as a background task."""
    global _application, _bg_task
    if _application is not None:
        return
    app = build_application()
    if app is None:
        logger.warning("TELEGRAM_BOT_TOKEN not set — Telegram channel disabled.")
        return

    _application = app
    await app.initialize()
    await app.start()
    await app.updater.start_polling(drop_pending_updates=True)
    logger.info("Telegram bot started (long-polling).")


async def stop_telegram() -> None:
    global _application
    if _application is None:
        return
    try:
        await _application.updater.stop()
        await _application.stop()
        await _application.shutdown()
    except Exception:
        logger.exception("error stopping telegram")
    _application = None
