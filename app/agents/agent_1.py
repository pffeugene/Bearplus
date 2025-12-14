"""Agent 1 - Data Ingestion."""
from typing import Any

from app.agents.base import BaseAgent


class Agent1(BaseAgent):
    """Agent for data ingestion."""

    def __init__(self):
        """Initialize Agent 1."""
        super().__init__("agent_1")

    async def execute(self, context: dict[str, Any]) -> dict[str, Any]:
        """Execute data ingestion.

        Args:
            context: Execution context

        Returns:
            Result with ingested data info
        """
        return {"status": "completed", "records_ingested": 0}
