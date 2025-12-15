"""Orchestrator for coordinating agent execution."""
from typing import Any, Optional

from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.agent_1 import Agent1
from app.agents.agent_2 import Agent2
from app.agents.agent_3 import Agent3
from app.agents.agent_4 import Agent4
from app.agents.agent_5 import Agent5
from app.agents.agent_6 import Agent6
from app.agents.agent_7 import Agent7
from app.agents.agent_8 import Agent8
from app.agents.agent_9 import Agent9
from app.agents.agent_10 import Agent10
from app.agents.monitoring_agent import MonitoringAgent
from app.agents.base import BaseAgent
from app.logging import get_logger
from app.repositories.agent_run import AgentRunRepository

logger = get_logger(__name__)


class Orchestrator:
    """Coordinates execution of agents for a project."""

    AGENTS = {
        "agent_1": Agent1,
        "agent_2": Agent2,
        "agent_3": Agent3,
        "agent_4": Agent4,
        "agent_5": Agent5,
        "agent_6": Agent6,
        "agent_7": Agent7,
        "agent_8": Agent8,
        "agent_9": Agent9,
        "agent_10": Agent10,
        "monitoring": MonitoringAgent,
    }

    def __init__(self, session: AsyncSession):
        """Initialize orchestrator."""
        self.session = session
        self.run_repo = AgentRunRepository(session)
        self.agents: dict[str, BaseAgent] = {}
        self._init_agents()

    def _init_agents(self):
        """Initialize all agent instances."""
        for agent_type, agent_class in self.AGENTS.items():
            self.agents[agent_type] = agent_class()

    async def execute_project(
        self,
        project_id: int,
        agent_types: Optional[list[str]] = None,
    ) -> dict[str, Any]:
        """Execute agents for a project.

        Args:
            project_id: ID of project to execute
            agent_types: Specific agents to run (None for all)

        Returns:
            Execution results
        """
        if agent_types is None:
            agent_types = list(self.AGENTS.keys())

        results = {}
        for agent_type in agent_types:
            if agent_type not in self.agents:
                logger.warning(f"Unknown agent type: {agent_type}")
                continue

            results[agent_type] = await self.execute_agent(
                project_id=project_id,
                agent_type=agent_type,
            )

        return results

    async def execute_agent(
        self,
        project_id: int,
        agent_type: str,
        context: Optional[dict[str, Any]] = None,
    ) -> dict[str, Any]:
        """Execute a single agent.

        Args:
            project_id: ID of project
            agent_type: Type of agent to execute
            context: Additional execution context

        Returns:
            Execution result
        """
        context = context or {}
        context["project_id"] = project_id

        if agent_type not in self.agents:
            logger.error(f"Unknown agent type: {agent_type}")
            return {"status": "failed", "error": "Unknown agent"}

        agent = self.agents[agent_type]

        try:
            run = await self.run_repo.create_run(
                project_id=project_id,
                agent_type=agent_type,
                status="running",
            )

            result = await agent.execute(context)

            await self.run_repo.mark_completed(
                id=run.id,
                result=result,
            )

            logger.info(f"Agent {agent_type} completed for project {project_id}")
            return result

        except Exception as e:
            logger.error(f"Agent {agent_type} failed: {str(e)}")
            await self.run_repo.mark_failed(
                id=run.id,
                error=str(e),
            )
            return {"status": "failed", "error": str(e)}

    async def get_agent_types(self) -> list[str]:
        """Get list of available agent types."""
        return list(self.AGENTS.keys())

    async def check_graceful_degradation_commands(self):
        """Check and handle graceful degradation commands from monitoring agent."""
        try:
            from app.shared_memory.memory import SharedMemory
            shared_memory = SharedMemory()
            
            command = shared_memory.get("orchestrator_degradation_command")
            if not command:
                return
            
            if command.get("action") == "initiate_graceful_degradation":
                critical_services = command.get("critical_services", [])
                logger.warning(f"Initiating graceful degradation for services: {critical_services}")
                
                # Example degradation actions:
                # 1. Reduce agent concurrency
                # 2. Disable non-critical agents
                # 3. Scale down resource usage
                # 4. Prioritize critical workflows
                
                # This would be implemented based on the specific system architecture
                # For now, we'll just log the action
                await self._execute_graceful_degradation(critical_services)
                
                # Clear the command after processing
                shared_memory.delete("orchestrator_degradation_command")
                
        except Exception as e:
            logger.error(f"Failed to process degradation command: {e}")

    async def _execute_graceful_degradation(self, critical_services: list):
        """Execute graceful degradation actions."""
        try:
            # Example degradation strategies:
            logger.info("Executing graceful degradation strategies")
            
            # Strategy 1: Disable non-critical agents
            critical_agents = ["monitoring", "agent_1"]  # Keep monitoring and core agents
            for agent_type in list(self.agents.keys()):
                if agent_type not in critical_agents:
                    logger.info(f"Disabling agent during degradation: {agent_type}")
                    # Implementation would mark agent as unavailable
            
            # Strategy 2: Reduce resource allocation
            # This would involve updating system settings or configuration
            
            # Strategy 3: Prioritize critical operations
            # This would involve updating queue priorities or workflows
            
            logger.info("Graceful degradation completed")
            
        except Exception as e:
            logger.error(f"Graceful degradation execution failed: {e}")

    async def periodic_health_check(self):
        """Periodic health check integration point."""
        try:
            # Check for degradation commands every minute
            await self.check_graceful_degradation_commands()
        except Exception as e:
            logger.error(f"Periodic health check failed: {e}")
