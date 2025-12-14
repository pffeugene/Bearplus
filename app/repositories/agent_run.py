"""Agent run repository."""
from datetime import datetime
from typing import Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import AgentRun
from app.repositories.base import BaseRepository


class AgentRunRepository(BaseRepository[AgentRun]):
    """Repository for AgentRun model."""

    def __init__(self, session: AsyncSession):
        """Initialize agent run repository."""
        super().__init__(session, AgentRun)

    async def get_by_project_id(self, project_id: int) -> list[AgentRun]:
        """Get agent runs for a project."""
        stmt = select(AgentRun).where(AgentRun.project_id == project_id)
        result = await self.session.execute(stmt)
        return result.scalars().all()

    async def get_by_status(self, status: str) -> list[AgentRun]:
        """Get agent runs by status."""
        stmt = select(AgentRun).where(AgentRun.status == status)
        result = await self.session.execute(stmt)
        return result.scalars().all()

    async def create_run(
        self,
        project_id: int,
        agent_type: str,
        status: str = "pending",
    ) -> AgentRun:
        """Create a new agent run."""
        run = AgentRun(
            project_id=project_id,
            agent_type=agent_type,
            status=status,
            created_at=datetime.utcnow(),
        )
        return await self.create(run)

    async def mark_completed(
        self,
        id: int,
        result: Optional[dict] = None,
        duration_ms: Optional[int] = None,
    ) -> Optional[AgentRun]:
        """Mark a run as completed."""
        return await self.update(
            id,
            status="completed",
            result=result,
            completed_at=datetime.utcnow(),
            duration_ms=duration_ms,
        )

    async def mark_failed(self, id: int, error: str) -> Optional[AgentRun]:
        """Mark a run as failed."""
        return await self.update(
            id,
            status="failed",
            error=error,
            completed_at=datetime.utcnow(),
        )
