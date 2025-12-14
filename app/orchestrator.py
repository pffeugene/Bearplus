from __future__ import annotations

import logging

from app.agents.base import Agent, AgentCapability

logger = logging.getLogger(__name__)


class Orchestrator:
    def __init__(self) -> None:
        self._agents: dict[str, Agent] = {}
        self._capabilities: dict[str, set[str]] = {}

    def register(self, agent: Agent) -> None:
        if agent.name in self._agents:
            raise ValueError(f"agent already registered: {agent.name}")
        self._agents[agent.name] = agent
        self._capabilities[agent.name] = {c.key for c in agent.capabilities}

    def has_capability(self, *, agent_name: str, capability_key: str) -> bool:
        return capability_key in self._capabilities.get(agent_name, set())

    def list_capabilities(self) -> dict[str, list[AgentCapability]]:
        return {name: list(agent.capabilities) for name, agent in self._agents.items()}

    async def run(self, *, agent_name: str, **kwargs: object) -> object:
        agent = self._agents.get(agent_name)
        if agent is None:
            raise KeyError(f"unknown agent: {agent_name}")
        logger.info("orchestrator running agent", extra={"agent": agent_name})
        return await agent.run(**kwargs)
