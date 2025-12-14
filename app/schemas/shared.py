from __future__ import annotations

from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


class PlatformTarget(str, Enum):
    web = "web"
    ios = "ios"
    android = "android"
    desktop = "desktop"


class ErrorResponse(BaseModel):
    code: str
    message: str
    details: Any | None = None


class APIErrorEnvelope(BaseModel):
    error: ErrorResponse


class Status(str, Enum):
    pending = "pending"
    running = "running"
    succeeded = "succeeded"
    failed = "failed"


class TaskStatus(BaseModel):
    task_id: str = Field(alias="taskId")
    status: Status
    progress: float = 0.0
    message: str | None = None

    model_config = {
        "populate_by_name": True,
    }
