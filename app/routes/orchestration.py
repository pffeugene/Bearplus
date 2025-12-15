"""Orchestration routes."""
from typing import Optional

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db_session
from app.errors import ResourceNotFoundError, ValidationError
from app.logging import get_logger
from app.orchestrator.orchestrator import Orchestrator
from app.repositories.project import ProjectRepository
from app.security import verify_api_key

logger = get_logger(__name__)
router = APIRouter(prefix="/orchestration", tags=["orchestration"])


@router.post(
    "/projects/{project_id}/launch",
    response_model=dict,
    status_code=status.HTTP_202_ACCEPTED,
    dependencies=[Depends(verify_api_key)],
)
async def launch_project(
    project_id: int,
    agents: Optional[list[str]] = None,
    session: AsyncSession = Depends(get_db_session),
):
    """Launch project execution.

    Args:
        project_id: Project ID to launch
        agents: Specific agents to run (optional)
        session: Database session

    Returns:
        Launch status

    Raises:
        ResourceNotFoundError: If project not found
    """
    project_repo = ProjectRepository(session)
    project = await project_repo.get_by_id(project_id)
    if not project:
        raise ResourceNotFoundError("Project", project_id)

    orchestrator = Orchestrator(session)

    try:
        result = await orchestrator.execute_project(
            project_id=project_id,
            agent_types=agents,
        )
        logger.info(f"Project {project_id} launched")
        return {
            "project_id": project_id,
            "status": "launched",
            "results": result,
        }
    except Exception as e:
        logger.error(f"Failed to launch project {project_id}: {str(e)}")
        raise ValidationError("Failed to launch project", {"error": str(e)})


@router.post(
    "/projects/batch-launch",
    response_model=dict,
    status_code=status.HTTP_202_ACCEPTED,
    dependencies=[Depends(verify_api_key)],
)
async def batch_launch_projects(
    project_ids: list[int],
    session: AsyncSession = Depends(get_db_session),
):
    """Launch multiple projects.

    Args:
        project_ids: List of project IDs
        session: Database session

    Returns:
        Batch launch status
    """
    orchestrator = Orchestrator(session)
    results = {}

    for project_id in project_ids:
        try:
            result = await orchestrator.execute_project(project_id)
            results[str(project_id)] = {"status": "launched", "result": result}
        except Exception as e:
            results[str(project_id)] = {"status": "failed", "error": str(e)}
            logger.error(f"Failed to launch project {project_id}: {str(e)}")

    logger.info(f"Batch launch completed: {len(project_ids)} projects")
    return {
        "total_projects": len(project_ids),
        "results": results,
    }


@router.get(
    "/agents",
    response_model=dict,
    dependencies=[Depends(verify_api_key)],
)
async def get_available_agents(session: AsyncSession = Depends(get_db_session)):
    """Get list of available agents.

    Args:
        session: Database session

    Returns:
        List of available agents
    """
    orchestrator = Orchestrator(session)
    agent_types = await orchestrator.get_agent_types()
    return {
        "agents": agent_types,
        "total": len(agent_types),
    }
