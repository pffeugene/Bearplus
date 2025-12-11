from __future__ import annotations

import asyncio
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status

from metadevdroid.api.auth import require_scopes
from metadevdroid.api.deps import SystemStateDep
from metadevdroid.api.models import PipelineRunRead, PipelineRunRequest

router = APIRouter(prefix="/pipelines", tags=["pipelines"])


@router.post(
    "/run",
    response_model=PipelineRunRead,
    status_code=status.HTTP_202_ACCEPTED,
)
async def run_pipeline(
    payload: PipelineRunRequest,
    state: SystemStateDep,
    _: Annotated[dict, Depends(require_scopes(["pipelines:run"]))],
) -> PipelineRunRead:
    project = await state.projects.get(payload.project_id)
    if project is None:
        raise HTTPException(status_code=404, detail="Project not found")

    run = await state.pipeline_runs.create(project_id=payload.project_id, pipeline=payload.pipeline)

    task = asyncio.create_task(state.pipeline_runner.run(run.id, payload.parameters))
    state.track_task(task)

    return PipelineRunRead(**run.model_dump())


@router.get("/runs/{run_id}", response_model=PipelineRunRead)
async def get_run(
    run_id: str,
    state: SystemStateDep,
    _: Annotated[dict, Depends(require_scopes(["pipelines:read"]))],
) -> PipelineRunRead:
    run = await state.pipeline_runs.get(run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="Run not found")
    return PipelineRunRead(**run.model_dump())
