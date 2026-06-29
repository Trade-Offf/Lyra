"""
In-memory task registry for ASR transcription jobs.

Each task holds:
- status: queued | running | done | error
- progress: 0-100 (int)
- text: final transcription (set when done)
- segments: list of segment dicts (set when done)
- error: error message string (set when error)
- queue: asyncio.Queue for pushing progress events to WebSocket consumers
"""

from __future__ import annotations

import asyncio
import uuid
from dataclasses import dataclass, field
from enum import Enum
from typing import Any


class TaskStatus(str, Enum):
    QUEUED = "queued"
    RUNNING = "running"
    DONE = "done"
    ERROR = "error"


@dataclass
class Task:
    task_id: str
    file_id: str
    status: TaskStatus = TaskStatus.QUEUED
    progress: int = 0
    text: str | None = None
    segments: list[dict[str, Any]] = field(default_factory=list)
    error: str | None = None
    queue: asyncio.Queue = field(default_factory=asyncio.Queue)


class TaskRegistry:
    """Thread-safe (GIL) in-memory store for Task objects."""

    def __init__(self) -> None:
        self._tasks: dict[str, Task] = {}
        # Reference to the running event loop; set once the app starts.
        self.loop: asyncio.AbstractEventLoop | None = None

    def create(self, file_id: str) -> Task:
        task_id = str(uuid.uuid4())
        task = Task(task_id=task_id, file_id=file_id)
        self._tasks[task_id] = task
        return task

    def get(self, task_id: str) -> Task | None:
        return self._tasks.get(task_id)

    # ------------------------------------------------------------------
    # Methods called from background threads via call_soon_threadsafe
    # ------------------------------------------------------------------

    def _push(self, task: Task, event: dict[str, Any]) -> None:
        """Push an event dict to the task's asyncio.Queue from any thread."""
        if self.loop is None:
            return
        self.loop.call_soon_threadsafe(task.queue.put_nowait, event)

    def set_running(self, task_id: str) -> None:
        task = self._tasks.get(task_id)
        if task is None:
            return
        task.status = TaskStatus.RUNNING
        self._push(task, {"status": TaskStatus.RUNNING, "progress": 0})

    def set_progress(self, task_id: str, progress: int) -> None:
        task = self._tasks.get(task_id)
        if task is None:
            return
        task.progress = progress
        self._push(task, {"status": TaskStatus.RUNNING, "progress": progress})

    def set_result(
        self,
        task_id: str,
        text: str,
        segments: list[dict[str, Any]],
    ) -> None:
        task = self._tasks.get(task_id)
        if task is None:
            return
        task.status = TaskStatus.DONE
        task.progress = 100
        task.text = text
        task.segments = segments
        self._push(
            task,
            {
                "status": TaskStatus.DONE,
                "progress": 100,
                "text": text,
                "segments": segments,
            },
        )

    def set_error(self, task_id: str, error: str) -> None:
        task = self._tasks.get(task_id)
        if task is None:
            return
        task.status = TaskStatus.ERROR
        task.error = error
        self._push(task, {"status": TaskStatus.ERROR, "error": error})


# Singleton used across the whole application
registry = TaskRegistry()
