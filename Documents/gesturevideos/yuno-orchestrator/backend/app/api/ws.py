"""WebSocket endpoint for live monitoring.

Two URLs:
  /ws/live              — global feed of every event across every execution
  /ws/live/{exec_id}    — scoped to a single execution
"""
from __future__ import annotations

import asyncio
import json

from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from loguru import logger

from app.runtime.events import bus

router = APIRouter()


async def _ws_loop(ws: WebSocket, execution_id: str | None) -> None:
    await ws.accept()
    queue = await bus.subscribe(execution_id)
    try:
        await ws.send_text(json.dumps({"type": "ws.connected", "execution_id": execution_id}))
        while True:
            try:
                event = await asyncio.wait_for(queue.get(), timeout=30)
                await ws.send_text(json.dumps(event, default=str))
            except asyncio.TimeoutError:
                # heartbeat keeps proxies / browsers from killing the connection
                await ws.send_text(json.dumps({"type": "ping"}))
    except WebSocketDisconnect:
        pass
    except Exception:
        logger.exception("websocket error")
    finally:
        await bus.unsubscribe(queue, execution_id)


@router.websocket("/ws/live")
async def ws_live_global(ws: WebSocket):
    await _ws_loop(ws, None)


@router.websocket("/ws/live/{execution_id}")
async def ws_live_scoped(ws: WebSocket, execution_id: str):
    await _ws_loop(ws, execution_id)
