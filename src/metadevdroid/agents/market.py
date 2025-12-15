from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict

from metadevdroid.shared_memory import MEMORY_KEYS, SharedMemory


@dataclass
class MarketAgent:
    """Stub Market agent.

    In a full system this would do market research; for now it ensures the key exists
    so downstream agents have a consistent dependency.
    """

    name: str = "market"

    async def run(self, *, run_id: str, memory: SharedMemory, services: Any) -> Dict[str, Any]:
        existing = memory.get(MEMORY_KEYS.market_outputs)
        if existing is None:
            memory.set(MEMORY_KEYS.market_outputs, "")
        return {"market_outputs_key": MEMORY_KEYS.market_outputs}
