from __future__ import annotations

import asyncio
from dataclasses import dataclass
from enum import Enum
from typing import Any, Awaitable, Callable


class TaskStatus(str, Enum):
    pending = "pending"
    running = "running"
    succeeded = "succeeded"
    failed = "failed"


@dataclass
class TaskRecord:
    status: TaskStatus
    result: Any | None = None
    error: dict[str, Any] | None = None


class TaskManager:
    def __init__(self) -> None:
        self._lock = asyncio.Lock()
        self._tasks: dict[str, TaskRecord] = {}

    async def create(self, task_id: str) -> None:
        async with self._lock:
            self._tasks[task_id] = TaskRecord(status=TaskStatus.pending)

    async def get(self, task_id: str) -> TaskRecord | None:
        async with self._lock:
            return self._tasks.get(task_id)

    async def run_async(self, task_id: str, coro_factory: Callable[[], Awaitable[Any]]) -> None:
        async with self._lock:
            if task_id not in self._tasks:
                self._tasks[task_id] = TaskRecord(status=TaskStatus.pending)
            self._tasks[task_id].status = TaskStatus.running

        async def _runner() -> None:
            try:
                result = await coro_factory()
                async with self._lock:
                    self._tasks[task_id].status = TaskStatus.succeeded
                    self._tasks[task_id].result = result
            except Exception as e:  # noqa: BLE001
                async with self._lock:
                    self._tasks[task_id].status = TaskStatus.failed
                    self._tasks[task_id].error = {
                        "code": "TASK_FAILED",
                        "message": str(e),
                        "type": type(e).__name__,
                    }

        asyncio.create_task(_runner())
