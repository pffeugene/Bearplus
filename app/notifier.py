from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
from dataclasses import dataclass


@dataclass
class ProgressEvent:
    task_id: str
    progress: float
    message: str | None = None


class Notifier:
    def __init__(self) -> None:
        self._queues: dict[str, list[asyncio.Queue[ProgressEvent]]] = {}
        self._lock = asyncio.Lock()

    async def publish(self, event: ProgressEvent) -> None:
        async with self._lock:
            queues = list(self._queues.get(event.task_id, []))
        for q in queues:
            q.put_nowait(event)

    async def subscribe(self, task_id: str) -> AsyncIterator[ProgressEvent]:
        q: asyncio.Queue[ProgressEvent] = asyncio.Queue()
        async with self._lock:
            self._queues.setdefault(task_id, []).append(q)

        try:
            while True:
                ev = await q.get()
                yield ev
        finally:
            async with self._lock:
                queues = self._queues.get(task_id, [])
                if q in queues:
                    queues.remove(q)
                if not queues and task_id in self._queues:
                    del self._queues[task_id]
