from __future__ import annotations

import asyncio
import time
import uuid
from dataclasses import dataclass

from app.schemas.shared import Status, TaskStatus


@dataclass
class TaskRecord:
    status: Status
    progress: float
    message: str | None
    created_at: float
    updated_at: float
    result: object | None = None
    error: str | None = None


class TaskStore:
    def __init__(self) -> None:
        self._lock = asyncio.Lock()
        self._tasks: dict[str, TaskRecord] = {}

    async def create(self) -> str:
        task_id = uuid.uuid4().hex
        now = time.time()
        async with self._lock:
            self._tasks[task_id] = TaskRecord(
                status=Status.pending,
                progress=0.0,
                message=None,
                created_at=now,
                updated_at=now,
            )
        return task_id

    async def update(
        self,
        task_id: str,
        *,
        status: Status | None = None,
        progress: float | None = None,
        message: str | None = None,
        result: object | None = None,
        error: str | None = None,
    ) -> None:
        now = time.time()
        async with self._lock:
            rec = self._tasks[task_id]
            if status is not None:
                rec.status = status
            if progress is not None:
                rec.progress = progress
            if message is not None:
                rec.message = message
            if result is not None:
                rec.result = result
            if error is not None:
                rec.error = error
            rec.updated_at = now

    async def get(self, task_id: str) -> TaskRecord | None:
        async with self._lock:
            return self._tasks.get(task_id)

    async def status(self, task_id: str) -> TaskStatus | None:
        rec = await self.get(task_id)
        if rec is None:
            return None
        return TaskStatus(taskId=task_id, status=rec.status, progress=rec.progress, message=rec.message)
