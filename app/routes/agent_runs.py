"""Agent run routes."""
from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db_session
from app.errors import ResourceNotFoundError
from app.logging import get_logger
from app.repositories.agent_run import AgentRunRepository
from app.schemas import AgentRunResponse
from app.security import verify_api_key

logger = get_logger(__name__)
router = APIRouter(prefix="/agent-runs", tags=["agent-runs"])


@router.get(
    "",
    response_model=list[AgentRunResponse],
    dependencies=[Depends(verify_api_key)],
)
async def list_agent_runs(
    project_id: int = None,
    status_filter: str = None,
    skip: int = 0,
    limit: int = 100,
    session: AsyncSession = Depends(get_db_session),
):
    """List agent runs.

    Args:
        project_id: Filter by project ID
        status_filter: Filter by status
        skip: Number of records to skip
        limit: Maximum records to return
        session: Database session

    Returns:
        List of agent runs
    """
    repo = AgentRunRepository(session)

    if project_id:
        runs = await repo.get_by_project_id(project_id)
    elif status_filter:
        runs = await repo.get_by_status(status_filter)
    else:
        runs = await repo.get_all(skip=skip, limit=limit)

    return runs[skip : skip + limit]


@router.get(
    "/{run_id}",
    response_model=AgentRunResponse,
    dependencies=[Depends(verify_api_key)],
)
async def get_agent_run(
    run_id: int,
    session: AsyncSession = Depends(get_db_session),
):
    """Get agent run details.

    Args:
        run_id: Run ID
        session: Database session

    Returns:
        Agent run details

    Raises:
        ResourceNotFoundError: If run not found
    """
    repo = AgentRunRepository(session)
    run = await repo.get_by_id(run_id)
    if not run:
        raise ResourceNotFoundError("AgentRun", run_id)
    return run
