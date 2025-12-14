from __future__ import annotations

import asyncio
from typing import Any


class SharedMemory:
    def __init__(self) -> None:
        self._lock = asyncio.Lock()
        self._data: dict[str, Any] = {}

    async def get(self, key: str, default: Any | None = None) -> Any:
        async with self._lock:
            return self._data.get(key, default)

    async def set(self, key: str, value: Any) -> None:
        async with self._lock:
            self._data[key] = value

    async def append_event(self, key: str, event: Any) -> None:
        async with self._lock:
            events = self._data.setdefault(key, [])
            if not isinstance(events, list):
                raise TypeError(f"SharedMemory key {key!r} is not a list")
            events.append(event)

    async def dump(self) -> dict[str, Any]:
        async with self._lock:
            return dict(self._data)
