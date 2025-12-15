"""Artifact repository."""
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Artifact
from app.repositories.base import BaseRepository


class ArtifactRepository(BaseRepository[Artifact]):
    """Repository for Artifact model."""

    def __init__(self, session: AsyncSession):
        """Initialize artifact repository."""
        super().__init__(session, Artifact)

    async def get_by_project_id(self, project_id: int) -> list[Artifact]:
        """Get artifacts for a project."""
        stmt = select(Artifact).where(Artifact.project_id == project_id)
        result = await self.session.execute(stmt)
        return result.scalars().all()

    async def get_by_type(self, artifact_type: str) -> list[Artifact]:
        """Get artifacts by type."""
        stmt = select(Artifact).where(Artifact.artifact_type == artifact_type)
        result = await self.session.execute(stmt)
        return result.scalars().all()

    async def create_artifact(
        self,
        project_id: int,
        name: str,
        artifact_type: str,
        content_path: str,
        size_bytes: int = 0,
        checksum: str = None,
    ) -> Artifact:
        """Create a new artifact."""
        artifact = Artifact(
            project_id=project_id,
            name=name,
            artifact_type=artifact_type,
            content_path=content_path,
            size_bytes=size_bytes,
            checksum=checksum,
            created_at=datetime.utcnow(),
        )
        return await self.create(artifact)
