"""Base agent interface."""
from abc import ABC, abstractmethod
from typing import Any


class BaseAgent(ABC):
    """Base interface for all agents."""

    def __init__(self, agent_type: str):
        """Initialize agent."""
        self.agent_type = agent_type

    @abstractmethod
    async def execute(self, context: dict[str, Any]) -> dict[str, Any]:
        """Execute agent logic.

        Args:
            context: Execution context with parameters

        Returns:
            Result dictionary with execution output
        """
        pass

    async def validate_input(self, context: dict[str, Any]) -> bool:
        """Validate input context.

        Args:
            context: Execution context

        Returns:
            True if valid, False otherwise
        """
        return True

    async def cleanup(self):
        """Cleanup resources."""
        pass
