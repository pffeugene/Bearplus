from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Protocol

from metadevdroid.shared_memory import SharedMemory


class Agent(Protocol):
    name: str

    async def run(self, *, run_id: str, memory: SharedMemory, services: Any) -> Any:  # pragma: no cover
        ...


@dataclass(frozen=True)
class AgentSpec:
    name: str
    depends_on: tuple[str, ...] = ()
    concurrency_hint: str | None = None
