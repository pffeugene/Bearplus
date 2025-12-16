from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class DevOpsShipRequest(BaseModel):
    run_id: str | None = Field(
        default=None,
        description="Client-generated run id. If omitted, the server will generate one.",
    )
    app_spec: dict[str, Any] = Field(default_factory=dict)
    force_rerun_qa: bool = Field(default=False)


class AgentRunResponse(BaseModel):
    run_id: str
    agent_name: str
    output: dict[str, Any]
    artifacts: dict[str, Any] = Field(default_factory=dict)
    logs: list[str] = Field(default_factory=list)


class DevOpsShipResponse(BaseModel):
    run_id: str
    qa: AgentRunResponse
    devops: AgentRunResponse
