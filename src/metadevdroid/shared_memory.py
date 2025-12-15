from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, Optional


@dataclass
class SharedMemory:
    """Simple in-process shared memory for agent runs."""

    _data: Dict[str, Any] = field(default_factory=dict)

    def get(self, key: str, default: Any = None) -> Any:
        return self._data.get(key, default)

    def set(self, key: str, value: Any) -> None:
        self._data[key] = value

    def require(self, key: str) -> Any:
        if key not in self._data:
            raise KeyError(f"Missing required memory key: {key}")
        return self._data[key]

    def snapshot(self) -> Dict[str, Any]:
        return dict(self._data)


@dataclass(frozen=True)
class MemoryKeys:
    market_outputs: str = "market.outputs"

    architect_prompt: str = "architect.prompt"
    architect_blueprint_markdown: str = "architect.blueprint_markdown"

    architect_blueprint_ref: str = "architect.blueprint_ref"
    architect_component_vector_refs: str = "architect.component_vector_refs"
    architect_quickref_cache_key: str = "architect.quickref_cache_key"


MEMORY_KEYS = MemoryKeys()
