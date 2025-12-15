from __future__ import annotations

import asyncio
from dataclasses import dataclass
from typing import Any, Dict, Sequence

from metadevdroid.agents.base import Agent, AgentSpec
from metadevdroid.agents.architect import ArchitectAgent
from metadevdroid.agents.market import MarketAgent
from metadevdroid.shared_memory import SharedMemory
from metadevdroid.storage.services import RuntimeServices


@dataclass
class Orchestrator:
    agents: Dict[str, Agent]
    specs: Dict[str, AgentSpec]
    services: RuntimeServices

    @classmethod
    def default(cls, services: RuntimeServices) -> "Orchestrator":
        market = MarketAgent()
        architect = ArchitectAgent()

        agents: Dict[str, Agent] = {market.name: market, architect.name: architect}
        specs = {
            market.name: AgentSpec(name=market.name, depends_on=(), concurrency_hint="cpu_light"),
            architect.name: AgentSpec(
                name=architect.name,
                depends_on=(market.name,),
                concurrency_hint="io_bound",
            ),
        }
        return cls(agents=agents, specs=specs, services=services)

    def upstream(self, agent_name: str) -> Sequence[str]:
        return list(self.specs[agent_name].depends_on)

    async def run(self, *, run_id: str, memory: SharedMemory, targets: Sequence[str]) -> Dict[str, Any]:
        to_run = self._expand_with_deps(targets)
        completed: set[str] = set()
        results: Dict[str, Any] = {}

        while len(completed) < len(to_run):
            ready = [
                name
                for name in to_run
                if name not in completed and all(dep in completed for dep in self.specs[name].depends_on)
            ]
            if not ready:
                missing = sorted(set(to_run) - completed)
                raise RuntimeError(f"Deadlock in orchestrator; remaining={missing}")

            # Run the whole ready set concurrently. Specs contain concurrency hints so the scheduler
            # could be made smarter later; for now we just expose the hint for tooling.
            async def _run_one(name: str) -> Any:
                return await self.agents[name].run(run_id=run_id, memory=memory, services=self.services)

            batch_results = await asyncio.gather(*[_run_one(n) for n in ready])
            for name, res in zip(ready, batch_results, strict=True):
                completed.add(name)
                results[name] = res

        return {k: results[k] for k in targets}

    def _expand_with_deps(self, targets: Sequence[str]) -> list[str]:
        expanded: set[str] = set()

        def _visit(name: str) -> None:
            if name in expanded:
                return
            for dep in self.specs[name].depends_on:
                _visit(dep)
            expanded.add(name)

        for t in targets:
            if t not in self.agents:
                raise KeyError(f"Unknown agent: {t}")
            _visit(t)
        return list(expanded)
