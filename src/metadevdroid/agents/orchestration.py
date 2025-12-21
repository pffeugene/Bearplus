"""Orchestration configuration for agent dependencies and triggers."""

from typing import Any, Dict, List, Optional
from uuid import UUID

from pydantic import BaseModel, Field


class AgentDependency(BaseModel):
    """Agent dependency configuration."""

    agent_type: str = Field(description="Type of agent this dependency applies to")
    depends_on: List[str] = Field(default_factory=list, description="Agent types this agent depends on")
    timeout_seconds: int = Field(default=300, description="Timeout for agent execution")
    max_retries: int = Field(default=3, description="Maximum retry attempts")
    retry_delay_seconds: int = Field(default=60, description="Delay between retries")


class OverseerConfig(BaseModel):
    """Configuration for Overseer Agent orchestration."""

    enabled: bool = Field(default=True, description="Whether overseer evaluation is enabled")
    auto_evaluate: bool = Field(default=True, description="Automatically evaluate completed agents")
    evaluation_timeout: int = Field(default=600, description="Timeout for evaluation operations")
    max_evaluations_per_hour: int = Field(default=100, description="Rate limiting for evaluations")
    quality_threshold: float = Field(default=0.6, description="Quality threshold for alerts")
    alert_enabled: bool = Field(default=True, description="Enable quality alerts")
    sop_auto_update: bool = Field(default=False, description="Automatically apply SOP updates")


class PipelineCheckpoint(BaseModel):
    """Pipeline checkpoint configuration for automatic evaluation."""

    name: str = Field(description="Checkpoint name")
    trigger_conditions: Dict[str, Any] = Field(
        default_factory=dict,
        description="Conditions that trigger evaluation"
    )
    agent_types: List[str] = Field(
        default_factory=list,
        description="Agent types to evaluate at this checkpoint"
    )
    evaluation_priority: str = Field(default="normal", description="Priority: low, normal, high")


class OrchestrationConfig(BaseModel):
    """Complete orchestration configuration."""

    overseer: OverseerConfig = Field(default_factory=OverseerConfig)
    agent_dependencies: Dict[str, AgentDependency] = Field(
        default_factory=dict,
        description="Agent type to dependency mapping"
    )
    pipeline_checkpoints: List[PipelineCheckpoint] = Field(
        default_factory=list,
        description="Pipeline checkpoints for automatic evaluation"
    )

    class Config:
        extra = "allow"


def get_default_orchestration_config() -> OrchestrationConfig:
    """Get default orchestration configuration."""
    
    # Default agent dependencies
    agent_dependencies = {
        "code_agent": AgentDependency(
            agent_type="code_agent",
            depends_on=["analysis_agent", "planning_agent"],
            timeout_seconds=1800,  # 30 minutes
            max_retries=2,
            retry_delay_seconds=120,
        ),
        "analysis_agent": AgentDependency(
            agent_type="analysis_agent",
            depends_on=[],
            timeout_seconds=900,  # 15 minutes
            max_retries=3,
            retry_delay_seconds=60,
        ),
        "planning_agent": AgentDependency(
            agent_type="planning_agent",
            depends_on=["analysis_agent"],
            timeout_seconds=600,  # 10 minutes
            max_retries=2,
            retry_delay_seconds=90,
        ),
    }
    
    # Default pipeline checkpoints
    pipeline_checkpoints = [
        PipelineCheckpoint(
            name="agent_completed",
            trigger_conditions={"status": "completed"},
            agent_types=["code_agent", "analysis_agent", "planning_agent"],
            evaluation_priority="normal",
        ),
        PipelineCheckpoint(
            name="pipeline_failed",
            trigger_conditions={"status": "failed"},
            agent_types=["code_agent", "analysis_agent", "planning_agent"],
            evaluation_priority="high",
        ),
        PipelineCheckpoint(
            name="manual_review",
            trigger_conditions={"manual": True},
            agent_types=["code_agent"],
            evaluation_priority="low",
        ),
    ]
    
    return OrchestrationConfig(
        overseer=OverseerConfig(),
        agent_dependencies=agent_dependencies,
        pipeline_checkpoints=pipeline_checkpoints,
    )