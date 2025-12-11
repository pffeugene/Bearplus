from __future__ import annotations

import asyncio


class AgentRegistry:
    def __init__(self) -> None:
        self._started = False

    async def start(self) -> None:
        await asyncio.sleep(0)
        self._started = True

    async def stop(self) -> None:
        await asyncio.sleep(0)
        self._started = False
