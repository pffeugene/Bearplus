from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Awaitable, Callable, Dict, Optional


State = Dict[str, Any]
AsyncNode = Callable[[State], Awaitable[State]]


@dataclass
class StateGraph:
    """Small subset of LangGraph's StateGraph used for deterministic agent flows.

    If langgraph is installed, callers can replace this with the real implementation.
    """

    nodes: Dict[str, AsyncNode] = field(default_factory=dict)
    edges: Dict[str, str] = field(default_factory=dict)
    entrypoint: Optional[str] = None
    finishpoint: Optional[str] = None

    def add_node(self, name: str, fn: AsyncNode) -> None:
        self.nodes[name] = fn

    def add_edge(self, src: str, dest: str) -> None:
        self.edges[src] = dest

    def set_entry_point(self, name: str) -> None:
        self.entrypoint = name

    def set_finish_point(self, name: str) -> None:
        self.finishpoint = name

    def compile(self) -> Callable[[State], Awaitable[State]]:
        if self.entrypoint is None or self.finishpoint is None:
            raise ValueError("Graph must have entry and finish points")

        async def _run(state: State) -> State:
            cur = self.entrypoint
            while True:
                node = self.nodes[cur]
                state = await node(state)
                if cur == self.finishpoint:
                    return state
                if cur not in self.edges:
                    raise RuntimeError(f"Missing edge from node {cur}")
                cur = self.edges[cur]

        return _run
