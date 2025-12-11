from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status

from metadevdroid.api.auth import require_scopes
from metadevdroid.api.deps import SystemStateDep
from metadevdroid.api.models import ProjectCreate, ProjectRead, ProjectUpdate

router = APIRouter(prefix="/projects", tags=["projects"])


@router.get("", response_model=list[ProjectRead])
async def list_projects(
    state: SystemStateDep,
    _: Annotated[dict, Depends(require_scopes(["projects:read"]))],
) -> list[ProjectRead]:
    projects = await state.projects.list()
    return [ProjectRead(**p.model_dump()) for p in projects]


@router.post("", response_model=ProjectRead, status_code=status.HTTP_201_CREATED)
async def create_project(
    payload: ProjectCreate,
    state: SystemStateDep,
    _: Annotated[dict, Depends(require_scopes(["projects:write"]))],
) -> ProjectRead:
    project = await state.projects.create(name=payload.name, description=payload.description)
    return ProjectRead(**project.model_dump())


@router.get("/{project_id}", response_model=ProjectRead)
async def get_project(
    project_id: str,
    state: SystemStateDep,
    _: Annotated[dict, Depends(require_scopes(["projects:read"]))],
) -> ProjectRead:
    project = await state.projects.get(project_id)
    if project is None:
        raise HTTPException(status_code=404, detail="Project not found")
    return ProjectRead(**project.model_dump())


@router.patch("/{project_id}", response_model=ProjectRead)
async def update_project(
    project_id: str,
    payload: ProjectUpdate,
    state: SystemStateDep,
    _: Annotated[dict, Depends(require_scopes(["projects:write"]))],
) -> ProjectRead:
    project = await state.projects.update(
        project_id,
        name=payload.name,
        description=payload.description,
    )
    if project is None:
        raise HTTPException(status_code=404, detail="Project not found")
    return ProjectRead(**project.model_dump())


@router.delete("/{project_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_project(
    project_id: str,
    state: SystemStateDep,
    _: Annotated[dict, Depends(require_scopes(["projects:write"]))],
) -> None:
    deleted = await state.projects.delete(project_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Project not found")
    return None
