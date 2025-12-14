from __future__ import annotations

import asyncio
from abc import ABC, abstractmethod
from collections.abc import AsyncIterator
from typing import Any


class EventBus(ABC):
    @abstractmethod
    async def publish(self, message: str) -> None:
        raise NotImplementedError

    @abstractmethod
    async def subscribe(self) -> AsyncIterator[str]:
        raise NotImplementedError

    async def close(self) -> None:  # pragma: no cover
        return


class InMemoryEventBus(EventBus):
    def __init__(self) -> None:
        self._subscribers: set[asyncio.Queue[str]] = set()
        self._lock = asyncio.Lock()

    async def publish(self, message: str) -> None:
        async with self._lock:
            for q in list(self._subscribers):
                q.put_nowait(message)

    async def subscribe(self) -> AsyncIterator[str]:
        q: asyncio.Queue[str] = asyncio.Queue()
        async with self._lock:
            self._subscribers.add(q)
        try:
            while True:
                yield await q.get()
        finally:
            async with self._lock:
                self._subscribers.discard(q)


class RedisEventBus(EventBus):
    def __init__(
        self,
        redis: Any,
        *,
        channel: str = "orchestrator-events",
        history_key: str | None = None,
        max_history: int = 1000,
    ) -> None:
        self.redis = redis
        self.channel = channel
        self.history_key = history_key or f"{channel}:history"
        self.max_history = max_history

    async def publish(self, message: str) -> None:
        await self.redis.publish(self.channel, message)
        await self.redis.rpush(self.history_key, message)
        if self.max_history:
            await self.redis.ltrim(self.history_key, -self.max_history, -1)

    async def subscribe(self) -> AsyncIterator[str]:
        pubsub = self.redis.pubsub()
        await pubsub.subscribe(self.channel)
        try:
            async for msg in pubsub.listen():
                if not msg or msg.get("type") != "message":
                    continue
                data = msg.get("data")
                if isinstance(data, bytes):
                    yield data.decode("utf-8")
                else:
                    yield str(data)
        finally:
            try:
                await pubsub.unsubscribe(self.channel)
            finally:
                await pubsub.close()

    async def close(self) -> None:
        try:
            await self.redis.close()
        except Exception:
            return
