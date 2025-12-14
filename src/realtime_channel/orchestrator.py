from __future__ import annotations

import asyncio
from dataclasses import dataclass

from .events import (
    AGENT_IDS,
    AgentLogEvent,
    AgentStatus,
    AgentStatusTransitionEvent,
    RunCompletedEvent,
)
from .service import RealtimeService


@dataclass(frozen=True)
class AgentStub:
    agent_id: str

    async def run(self, *, run_id: str, service: RealtimeService) -> None:
        await service.emit(
            AgentStatusTransitionEvent(
                run_id=run_id,
                agent_id=self.agent_id,
                from_status=AgentStatus.pending,
                to_status=AgentStatus.running,
            )
        )
        await service.emit(
            AgentLogEvent(
                run_id=run_id,
                agent_id=self.agent_id,
                message=f"{self.agent_id} started",
            )
        )
        await asyncio.sleep(0)
        await service.emit(
            AgentStatusTransitionEvent(
                run_id=run_id,
                agent_id=self.agent_id,
                from_status=AgentStatus.running,
                to_status=AgentStatus.succeeded,
            )
        )


class Orchestrator:
    def __init__(self, *, service: RealtimeService) -> None:
        self.service = service
        self.agents = [AgentStub(agent_id=a) for a in AGENT_IDS]

    async def run(self, *, run_id: str) -> None:
        for agent in self.agents:
            await agent.run(run_id=run_id, service=self.service)

        await self.service.emit(RunCompletedEvent(run_id=run_id, status="succeeded"))
