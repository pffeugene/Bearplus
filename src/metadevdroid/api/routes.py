"""API routes for agent management."""

import logging
from typing import List, Optional

from fastapi import APIRouter, HTTPException, Request

from ..models.schemas import AgentRunRequest, AgentRunResponse

logger = logging.getLogger(__name__)

router = APIRouter()


@router.post("/agents/product-owner/run", response_model=AgentRunResponse)
async def run_product_owner_agent(request: Request, run_request: AgentRunRequest):
    """Trigger a Product Owner agent run.

    Args:
        run_request: Request containing project_brief and optional context

    Returns:
        AgentRunResponse with run details
    """
    logger.info(f"Received Product Owner agent run request")

    try:
        orchestrator = request.app.state.orchestrator
        memory = request.app.state.memory

        output = await orchestrator.run_product_owner_stage(
            project_brief=run_request.project_brief,
            additional_context=run_request.additional_context,
        )

        run_id = output.get("run_id")
        if not run_id:
            raise HTTPException(status_code=500, detail="Failed to create run")

        run_response = memory.get_run(run_id)
        if not run_response:
            raise HTTPException(status_code=500, detail="Failed to retrieve run")

        return run_response

    except ValueError as e:
        logger.error(f"Validation error: {str(e)}")
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"Error running Product Owner agent: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/agents/product-owner/runs/{run_id}", response_model=AgentRunResponse)
async def get_product_owner_run(request: Request, run_id: str):
    """Get details of a specific Product Owner agent run.

    Args:
        run_id: Unique identifier for the run

    Returns:
        AgentRunResponse with run details and artifacts
    """
    logger.info(f"Fetching run {run_id}")

    memory = request.app.state.memory
    run_response = memory.get_run(run_id)

    if not run_response:
        raise HTTPException(status_code=404, detail=f"Run {run_id} not found")

    return run_response


@router.get("/agents/product-owner/runs", response_model=List[AgentRunResponse])
async def list_product_owner_runs(request: Request, limit: int = 100):
    """List all Product Owner agent runs.

    Args:
        limit: Maximum number of runs to return

    Returns:
        List of AgentRunResponse objects
    """
    logger.info(f"Listing Product Owner runs (limit={limit})")

    memory = request.app.state.memory
    runs = memory.list_runs(agent_type="product_owner", limit=limit)

    return runs


@router.get("/agents/product-owner/artifacts/{run_id}")
async def get_product_owner_artifacts(request: Request, run_id: str):
    """Get stored artifacts from a Product Owner agent run.

    Args:
        run_id: Unique identifier for the run

    Returns:
        PRD artifacts in JSON format
    """
    logger.info(f"Fetching artifacts for run {run_id}")

    memory = request.app.state.memory
    run_response = memory.get_run(run_id)

    if not run_response:
        raise HTTPException(status_code=404, detail=f"Run {run_id} not found")

    if not run_response.prd_artifact:
        raise HTTPException(status_code=404, detail=f"No artifacts found for run {run_id}")

    return run_response.prd_artifact.model_dump()


@router.post("/agents/product-owner/search")
async def search_prd_artifacts(request: Request, query: str, n_results: int = 5):
    """Search PRD artifacts using semantic search.

    Args:
        query: Search query
        n_results: Number of results to return

    Returns:
        List of matching PRD metadata
    """
    logger.info(f"Searching PRD artifacts with query: {query[:50]}")

    memory = request.app.state.memory
    results = memory.search_prds(query, n_results)

    return {"query": query, "results": results}
