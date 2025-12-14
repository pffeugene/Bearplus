"""Artifact management routes."""
from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db_session
from app.errors import ResourceNotFoundError
from app.logging import get_logger
from app.repositories.artifact import ArtifactRepository
from app.schemas import ArtifactCreate, ArtifactResponse
from app.security import verify_api_key

logger = get_logger(__name__)
router = APIRouter(prefix="/artifacts", tags=["artifacts"])


@router.post(
    "",
    response_model=ArtifactResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(verify_api_key)],
)
async def create_artifact(
    artifact: ArtifactCreate,
    session: AsyncSession = Depends(get_db_session),
):
    """Create a new artifact.

    Args:
        artifact: Artifact creation data
        session: Database session

    Returns:
        Created artifact
    """
    repo = ArtifactRepository(session)
    created = await repo.create_artifact(
        project_id=artifact.project_id,
        name=artifact.name,
        artifact_type=artifact.artifact_type,
        content_path=artifact.content_path,
        size_bytes=artifact.size_bytes,
        checksum=artifact.checksum,
    )
    logger.info(f"Artifact created: {created.id}")
    return created


@router.get(
    "",
    response_model=list[ArtifactResponse],
    dependencies=[Depends(verify_api_key)],
)
async def list_artifacts(
    project_id: int = None,
    artifact_type: str = None,
    skip: int = 0,
    limit: int = 100,
    session: AsyncSession = Depends(get_db_session),
):
    """List artifacts.

    Args:
        project_id: Filter by project ID
        artifact_type: Filter by artifact type
        skip: Number of records to skip
        limit: Maximum records to return
        session: Database session

    Returns:
        List of artifacts
    """
    repo = ArtifactRepository(session)

    if project_id:
        artifacts = await repo.get_by_project_id(project_id)
    elif artifact_type:
        artifacts = await repo.get_by_type(artifact_type)
    else:
        artifacts = await repo.get_all(skip=skip, limit=limit)

    return artifacts[skip : skip + limit]


@router.get(
    "/{artifact_id}",
    response_model=ArtifactResponse,
    dependencies=[Depends(verify_api_key)],
)
async def get_artifact(
    artifact_id: int,
    session: AsyncSession = Depends(get_db_session),
):
    """Get artifact details.

    Args:
        artifact_id: Artifact ID
        session: Database session

    Returns:
        Artifact details

    Raises:
        ResourceNotFoundError: If artifact not found
    """
    repo = ArtifactRepository(session)
    artifact = await repo.get_by_id(artifact_id)
    if not artifact:
        raise ResourceNotFoundError("Artifact", artifact_id)
    return artifact


@router.delete(
    "/{artifact_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(verify_api_key)],
)
async def delete_artifact(
    artifact_id: int,
    session: AsyncSession = Depends(get_db_session),
):
    """Delete artifact.

    Args:
        artifact_id: Artifact ID
        session: Database session

    Raises:
        ResourceNotFoundError: If artifact not found
    """
    repo = ArtifactRepository(session)
    deleted = await repo.delete(artifact_id)
    if not deleted:
        raise ResourceNotFoundError("Artifact", artifact_id)
    logger.info(f"Artifact deleted: {artifact_id}")
