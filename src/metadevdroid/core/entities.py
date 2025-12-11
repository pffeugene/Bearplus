from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel


class Project(BaseModel):
    id: str
    name: str
    description: str | None
    created_at: datetime
    updated_at: datetime


class PipelineRun(BaseModel):
    id: str
    project_id: str
    pipeline: str
    status: str
    created_at: datetime
    updated_at: datetime
    output: str | None = None
    error: str | None = None
