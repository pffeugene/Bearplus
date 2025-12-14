"""Pydantic schemas for API requests/responses."""
from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict


class ProjectCreate(BaseModel):
    """Schema for creating a project."""

    name: str
    description: Optional[str] = None


class ProjectUpdate(BaseModel):
    """Schema for updating a project."""

    name: Optional[str] = None
    description: Optional[str] = None
    status: Optional[str] = None


class ProjectResponse(BaseModel):
    """Schema for project response."""

    id: int
    name: str
    description: Optional[str]
    status: str
    created_at: datetime
    updated_at: datetime
    created_by: Optional[str]

    model_config = ConfigDict(from_attributes=True)


class AgentRunCreate(BaseModel):
    """Schema for creating an agent run."""

    project_id: int
    agent_type: str


class AgentRunResponse(BaseModel):
    """Schema for agent run response."""

    id: int
    project_id: int
    agent_type: str
    status: str
    result: Optional[dict]
    error: Optional[str]
    started_at: Optional[datetime]
    completed_at: Optional[datetime]
    duration_ms: Optional[int]
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class ArtifactCreate(BaseModel):
    """Schema for creating an artifact."""

    project_id: int
    name: str
    artifact_type: str
    content_path: str
    size_bytes: int = 0
    checksum: Optional[str] = None


class ArtifactResponse(BaseModel):
    """Schema for artifact response."""

    id: int
    project_id: int
    name: str
    artifact_type: str
    content_path: str
    size_bytes: int
    checksum: Optional[str]
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class SystemSettingCreate(BaseModel):
    """Schema for creating a system setting."""

    key: str
    value: str
    description: Optional[str] = None
    category: str = "general"
    is_secret: bool = False


class SystemSettingUpdate(BaseModel):
    """Schema for updating a system setting."""

    value: str
    description: Optional[str] = None
    category: Optional[str] = None
    is_secret: Optional[bool] = None


class SystemSettingResponse(BaseModel):
    """Schema for system setting response."""

    id: int
    key: str
    value: str
    description: Optional[str]
    category: str
    is_secret: bool
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class ErrorResponse(BaseModel):
    """Error response with v2.0 semantics."""

    code: str
    message: str
    details: Optional[dict] = None
    timestamp: datetime


class HealthCheckResponse(BaseModel):
    """Health check response."""

    status: str
    version: str
    database: str
