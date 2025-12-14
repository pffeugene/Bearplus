from __future__ import annotations

import uuid
from datetime import datetime, timezone
from enum import StrEnum
from typing import Annotated, Literal, Union

from pydantic import BaseModel, Field


class AgentStatus(StrEnum):
    pending = "pending"
    running = "running"
    succeeded = "succeeded"
    failed = "failed"


class LogLevel(StrEnum):
    debug = "debug"
    info = "info"
    warning = "warning"
    error = "error"


class BaseEvent(BaseModel):
    event_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    seq: int | None = None
    timestamp: datetime = Field(default_factory=lambda: datetime.now(tz=timezone.utc))
    run_id: str
    event_type: str


class AgentStatusTransitionEvent(BaseEvent):
    event_type: Literal["agent.status"] = "agent.status"
    agent_id: str
    from_status: AgentStatus
    to_status: AgentStatus


class AgentLogEvent(BaseEvent):
    event_type: Literal["agent.log"] = "agent.log"
    agent_id: str
    level: LogLevel = LogLevel.info
    message: str


class AgentErrorEvent(BaseEvent):
    event_type: Literal["agent.error"] = "agent.error"
    agent_id: str
    message: str


class RunCompletedEvent(BaseEvent):
    event_type: Literal["run.completed"] = "run.completed"
    status: Literal["succeeded", "failed"]


class RunErrorEvent(BaseEvent):
    event_type: Literal["run.error"] = "run.error"
    message: str


RealtimeEvent = Annotated[
    Union[
        AgentStatusTransitionEvent,
        AgentLogEvent,
        AgentErrorEvent,
        RunCompletedEvent,
        RunErrorEvent,
    ],
    Field(discriminator="event_type"),
]


AGENT_IDS: tuple[str, ...] = tuple(f"agent_{i}" for i in range(1, 11))
