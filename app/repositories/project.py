"""Project repository."""
from datetime import datetime
from typing import Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models import Project
from app.repositories.base import BaseRepository


class ProjectRepository(BaseRepository[Project]):
    """Repository for Project model."""

    def __init__(self, session: AsyncSession):
        """Initialize project repository."""
        super().__init__(session, Project)

    async def get_with_relations(self, id: int) -> Optional[Project]:
        """Get project with its relations (runs, artifacts)."""
        stmt = (
            select(Project)
            .where(Project.id == id)
            .options(selectinload(Project.runs), selectinload(Project.artifacts))
        )
        result = await self.session.execute(stmt)
        return result.scalars().first()

    async def get_all_with_relations(self, skip: int = 0, limit: int = 100) -> list[Project]:
        """Get all projects with relations."""
        stmt = (
            select(Project)
            .options(selectinload(Project.runs), selectinload(Project.artifacts))
            .offset(skip)
            .limit(limit)
        )
        result = await self.session.execute(stmt)
        return result.scalars().unique().all()

    async def get_by_status(self, status: str) -> list[Project]:
        """Get projects by status."""
        stmt = select(Project).where(Project.status == status)
        result = await self.session.execute(stmt)
        return result.scalars().all()

    async def create_project(
        self, name: str, description: Optional[str] = None, created_by: Optional[str] = None
    ) -> Project:
        """Create a new project."""
        now = datetime.utcnow()
        project = Project(
            name=name,
            description=description,
            status="draft",
            created_at=now,
            updated_at=now,
            created_by=created_by,
        )
        return await self.create(project)
