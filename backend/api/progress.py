"""
WebSocket endpoint: /progress/{task_id}

Protocol
--------
The server pushes JSON frames until transcription completes or fails:

  {"status": "queued",   "progress": 0}
  {"status": "running",  "progress": <0-99>}   # one or more
  {"status": "done",     "progress": 100, "text": "...", "segments": [...]}
  {"status": "error",    "error": "<message>"}

The connection is closed by the server after "done" or "error".
If the client connects to a task that is already done, the final frame is
sent immediately and the connection is closed.
"""

from __future__ import annotations

import asyncio
import json
import logging

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from backend.task_manager import TaskStatus, registry

logger = logging.getLogger(__name__)

ws_router = APIRouter()

_PING_INTERVAL = 15  # seconds between keepalive pings while waiting


@ws_router.websocket("/progress/{task_id}")
async def progress(websocket: WebSocket, task_id: str) -> None:
    await websocket.accept()

    task = registry.get(task_id)
    if task is None:
        await websocket.send_text(json.dumps({"status": "error", "error": "task not found"}))
        await websocket.close()
        return

    # If the task already finished before the client connected, reply instantly.
    if task.status == TaskStatus.DONE:
        await websocket.send_text(
            json.dumps(
                {
                    "status": TaskStatus.DONE,
                    "progress": 100,
                    "text": task.text,
                    "segments": task.segments,
                }
            )
        )
        await websocket.close()
        return

    if task.status == TaskStatus.ERROR:
        await websocket.send_text(json.dumps({"status": TaskStatus.ERROR, "error": task.error}))
        await websocket.close()
        return

    # Stream events from the queue until done/error
    try:
        while True:
            try:
                event = await asyncio.wait_for(task.queue.get(), timeout=_PING_INTERVAL)
            except asyncio.TimeoutError:
                # Send a keepalive ping so the connection doesn't time out
                try:
                    await websocket.send_text(
                        json.dumps({"status": task.status, "progress": task.progress})
                    )
                except WebSocketDisconnect:
                    break
                continue

            payload: dict = {"status": str(event["status"]), "progress": event.get("progress", 0)}

            if event["status"] == TaskStatus.DONE:
                payload["text"] = event.get("text", "")
                payload["segments"] = event.get("segments", [])
                try:
                    msg = json.dumps(payload)
                except (TypeError, ValueError) as exc:
                    logger.error("Failed to serialise done payload: %s", exc)
                    await websocket.send_text(
                        json.dumps({"status": "error", "error": f"Serialisation error: {exc}"})
                    )
                    break
                await websocket.send_text(msg)
                break

            if event["status"] == TaskStatus.ERROR:
                payload["error"] = event.get("error", "unknown error")
                await websocket.send_text(json.dumps(payload))
                break

            # QUEUED or RUNNING progress update
            try:
                await websocket.send_text(json.dumps(payload))
            except WebSocketDisconnect:
                logger.info("Client disconnected from /progress/%s", task_id)
                return

    except WebSocketDisconnect:
        logger.info("Client disconnected from /progress/%s", task_id)
        return
    finally:
        try:
            await websocket.close()
        except Exception:
            pass
