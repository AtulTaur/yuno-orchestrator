"""APScheduler integration — runs agents on cron schedules.

The scheduler picks up every agent that has a `schedule` set (cron string) and
fires it with a default prompt: "Run your scheduled task." Customize as needed.
"""
from __future__ import annotations

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger
from loguru import logger
from sqlalchemy import select

from app.core.database import AsyncSessionLocal
from app.models.agent import Agent
from app.runtime.orchestrator import run_single_agent


_scheduler: AsyncIOScheduler | None = None


async def _run_scheduled(agent_id: str) -> None:
    async with AsyncSessionLocal() as db:
        agent = await db.get(Agent, agent_id)
        if not agent:
            return
        await run_single_agent(
            agent, "Run your scheduled task.", db,
            trigger="schedule", channel="schedule",
        )


async def refresh_jobs() -> None:
    """Re-read the DB and update the scheduler's jobs to match."""
    if _scheduler is None:
        return
    _scheduler.remove_all_jobs()
    async with AsyncSessionLocal() as db:
        result = await db.execute(select(Agent))
        for agent in result.scalars().all():
            if not agent.schedule:
                continue
            try:
                trigger = CronTrigger.from_crontab(agent.schedule)
                _scheduler.add_job(
                    _run_scheduled,
                    trigger=trigger,
                    args=[agent.id],
                    id=f"agent-{agent.id}",
                    replace_existing=True,
                )
                logger.info(f"scheduled agent {agent.name} ({agent.schedule})")
            except Exception as e:
                logger.warning(f"bad cron for agent {agent.name}: {e}")


async def start_scheduler() -> None:
    global _scheduler
    if _scheduler is not None:
        return
    _scheduler = AsyncIOScheduler(timezone="UTC")
    _scheduler.start()
    await refresh_jobs()
    logger.info("scheduler started")


async def stop_scheduler() -> None:
    global _scheduler
    if _scheduler is None:
        return
    _scheduler.shutdown(wait=False)
    _scheduler = None
