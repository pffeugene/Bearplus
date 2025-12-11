from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class HealthResponse(BaseModel):
    status: str = "ok"
    time: datetime


class ProjectCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=2000)


class ProjectUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=2000)


class ProjectRead(BaseModel):
    id: str
    name: str
    description: str | None
    created_at: datetime
    updated_at: datetime


class PipelineRunRequest(BaseModel):
    project_id: str
    pipeline: str = Field(default="generate", max_length=200)
    parameters: dict[str, Any] = Field(default_factory=dict)


class PipelineRunRead(BaseModel):
    id: str
    project_id: str
    pipeline: str
    status: str
    created_at: datetime
    updated_at: datetime
    output: str | None = None
    error: str | None = None


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int
    scope: str


class UserRead(BaseModel):
    username: str
    scopes: list[str]
