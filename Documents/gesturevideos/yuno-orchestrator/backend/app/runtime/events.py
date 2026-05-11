"""Tiny in-memory pub/sub for streaming agent events to WebSocket clients.

Every event also lands in the DB (Message table) for persistence. This bus is
the *live* channel for the monitoring UI.
"""
from __future__ import annotations

import asyncio
from typing import Any, Dict, Set


class EventBus:
    def __init__(self) -> None:
        # execution_id -> set of asyncio.Queue
        self._subscribers: Dict[str, Set[asyncio.Queue]] = {}
        # global subscribers (live feed across all executions)
        self._global: Set[asyncio.Queue] = set()
        self._lock = asyncio.Lock()

    async def subscribe(self, execution_id: str | None = None) -> asyncio.Queue:
        q: asyncio.Queue = asyncio.Queue(maxsize=1024)
        async with self._lock:
            if execution_id is None:
                self._global.add(q)
            else:
                self._subscribers.setdefault(execution_id, set()).add(q)
        return q

    async def unsubscribe(self, q: asyncio.Queue, execution_id: str | None = None) -> None:
        async with self._lock:
            if execution_id is None:
                self._global.discard(q)
            else:
                subs = self._subscribers.get(execution_id)
                if subs:
                    subs.discard(q)
                    if not subs:
                        self._subscribers.pop(execution_id, None)

    async def publish(self, execution_id: str, event: Dict[str, Any]) -> None:
        payload = {"execution_id": execution_id, **event}
        async with self._lock:
            targets = list(self._global) + list(self._subscribers.get(execution_id, set()))
        for q in targets:
            try:
                q.put_nowait(payload)
            except asyncio.QueueFull:
                # slow consumer — drop the oldest item then retry
                try:
                    q.get_nowait()
                    q.put_nowait(payload)
                except Exception:
                    pass


bus = EventBus()
