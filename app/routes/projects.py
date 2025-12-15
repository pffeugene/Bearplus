"""Project management routes."""

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db_session
from app.errors import ResourceNotFoundError
from app.logging import get_logger
from app.repositories.project import ProjectRepository
from app.schemas import ProjectCreate, ProjectResponse, ProjectUpdate
from app.security import verify_api_key

logger = get_logger(__name__)
router = APIRouter(prefix="/projects", tags=["projects"])


@router.post(
    "",
    response_model=ProjectResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(verify_api_key)],
)
async def create_project(
    project: ProjectCreate,
    session: AsyncSession = Depends(get_db_session),
):
    """Create a new project.

    Args:
        project: Project creation data
        session: Database session

    Returns:
        Created project
    """
    repo = ProjectRepository(session)
    created = await repo.create_project(
        name=project.name,
        description=project.description,
    )
    logger.info(f"Project created: {created.id}")
    return created


@router.get(
    "",
    response_model=list[ProjectResponse],
    dependencies=[Depends(verify_api_key)],
)
async def list_projects(
    skip: int = 0,
    limit: int = 100,
    session: AsyncSession = Depends(get_db_session),
):
    """List projects.

    Args:
        skip: Number of records to skip
        limit: Maximum records to return
        session: Database session

    Returns:
        List of projects
    """
    repo = ProjectRepository(session)
    projects = await repo.get_all_with_relations(skip=skip, limit=limit)
    return projects


@router.get(
    "/{project_id}",
    response_model=ProjectResponse,
    dependencies=[Depends(verify_api_key)],
)
async def get_project(
    project_id: int,
    session: AsyncSession = Depends(get_db_session),
):
    """Get project details.

    Args:
        project_id: Project ID
        session: Database session

    Returns:
        Project details

    Raises:
        ResourceNotFoundError: If project not found
    """
    repo = ProjectRepository(session)
    project = await repo.get_with_relations(project_id)
    if not project:
        raise ResourceNotFoundError("Project", project_id)
    return project


@router.put(
    "/{project_id}",
    response_model=ProjectResponse,
    dependencies=[Depends(verify_api_key)],
)
async def update_project(
    project_id: int,
    update_data: ProjectUpdate,
    session: AsyncSession = Depends(get_db_session),
):
    """Update project.

    Args:
        project_id: Project ID
        update_data: Update data
        session: Database session

    Returns:
        Updated project

    Raises:
        ResourceNotFoundError: If project not found
    """
    repo = ProjectRepository(session)
    update_dict = update_data.model_dump(exclude_unset=True)
    project = await repo.update(project_id, **update_dict)
    if not project:
        raise ResourceNotFoundError("Project", project_id)
    logger.info(f"Project updated: {project_id}")
    return project


@router.delete(
    "/{project_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(verify_api_key)],
)
async def delete_project(
    project_id: int,
    session: AsyncSession = Depends(get_db_session),
):
    """Delete project.

    Args:
        project_id: Project ID
        session: Database session

    Raises:
        ResourceNotFoundError: If project not found
    """
    repo = ProjectRepository(session)
    deleted = await repo.delete(project_id)
    if not deleted:
        raise ResourceNotFoundError("Project", project_id)
    logger.info(f"Project deleted: {project_id}")


@router.get(
    "/{project_id}/history",
    response_model=dict,
    dependencies=[Depends(verify_api_key)],
)
async def get_project_history(
    project_id: int,
    session: AsyncSession = Depends(get_db_session),
):
    """Get project execution history.

    Args:
        project_id: Project ID
        session: Database session

    Returns:
        Project history

    Raises:
        ResourceNotFoundError: If project not found
    """
    repo = ProjectRepository(session)
    project = await repo.get_with_relations(project_id)
    if not project:
        raise ResourceNotFoundError("Project", project_id)

    runs = [
        {
            "id": run.id,
            "agent_type": run.agent_type,
            "status": run.status,
            "created_at": run.created_at,
            "duration_ms": run.duration_ms,
        }
        for run in project.runs
    ]

    return {
        "project_id": project.id,
        "total_runs": len(runs),
        "runs": runs,
    }
