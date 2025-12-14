from __future__ import annotations

import asyncio
import random
from collections.abc import Awaitable, Callable
from dataclasses import dataclass


class AgentError(RuntimeError):
    pass


@dataclass(frozen=True)
class AgentCapability:
    key: str
    description: str


class RetryMixin:
    async def _with_retry(
        self,
        fn: Callable[[], Awaitable[object]],
        *,
        attempts: int = 3,
        base_delay_s: float = 0.25,
        max_delay_s: float = 2.0,
        retriable: tuple[type[BaseException], ...] = (Exception,),
    ) -> object:
        last_err: BaseException | None = None
        for i in range(attempts):
            try:
                return await fn()
            except retriable as e:  # noqa: PERF203
                last_err = e
                if i == attempts - 1:
                    break
                delay = min(max_delay_s, base_delay_s * (2**i))
                delay = delay * (0.75 + random.random() * 0.5)
                await asyncio.sleep(delay)
        assert last_err is not None
        raise last_err


class Agent:
    name: str
    capabilities: list[AgentCapability]

    async def run(self, *args: object, **kwargs: object) -> object:  # pragma: no cover
        raise NotImplementedError
