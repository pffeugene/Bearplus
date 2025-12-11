"""Pydantic schemas for data validation and serialization."""

from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class AgentRunStatus(str, Enum):
    """Status of an agent run."""

    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"


class AgentRunRequest(BaseModel):
    """Request to run an agent."""

    project_brief: str = Field(..., description="Brief description of the project")
    additional_context: Optional[Dict[str, Any]] = Field(
        default=None, description="Additional context for the agent"
    )


class Persona(BaseModel):
    """User persona definition."""

    name: str = Field(..., description="Persona name")
    description: str = Field(..., description="Detailed description of the persona")
    goals: List[str] = Field(default_factory=list, description="Primary goals")
    pain_points: List[str] = Field(default_factory=list, description="Pain points to address")
    characteristics: Dict[str, str] = Field(
        default_factory=dict, description="Additional characteristics"
    )


class Requirement(BaseModel):
    """Product requirement definition."""

    id: str = Field(..., description="Unique identifier for the requirement")
    title: str = Field(..., description="Requirement title")
    description: str = Field(..., description="Detailed description")
    priority: str = Field(..., description="Priority level (high, medium, low)")
    category: str = Field(..., description="Category (functional, non-functional, etc.)")


class SuccessMetric(BaseModel):
    """Success metric definition."""

    name: str = Field(..., description="Metric name")
    description: str = Field(..., description="What this metric measures")
    target: str = Field(..., description="Target value or goal")
    measurement_method: str = Field(..., description="How to measure this metric")


class PRDArtifact(BaseModel):
    """Product Requirements Document artifact."""

    project_name: str = Field(..., description="Name of the project")
    executive_summary: str = Field(..., description="High-level overview")
    target_audience: str = Field(..., description="Target audience description")
    market_context: str = Field(..., description="Market research and context")
    personas: List[Persona] = Field(default_factory=list, description="User personas")
    requirements: List[Requirement] = Field(default_factory=list, description="Requirements list")
    success_metrics: List[SuccessMetric] = Field(
        default_factory=list, description="Success metrics"
    )
    technical_constraints: Optional[str] = Field(
        default=None, description="Technical constraints or considerations"
    )
    competitive_analysis: Optional[str] = Field(
        default=None, description="Analysis of competitors"
    )


class AgentRunResponse(BaseModel):
    """Response from an agent run."""

    run_id: str = Field(..., description="Unique identifier for this run")
    status: AgentRunStatus = Field(..., description="Current status of the run")
    created_at: datetime = Field(..., description="When the run was created")
    updated_at: datetime = Field(..., description="When the run was last updated")
    prd_artifact: Optional[PRDArtifact] = Field(default=None, description="Generated PRD artifact")
    error_message: Optional[str] = Field(default=None, description="Error message if failed")
    metadata: Dict[str, Any] = Field(default_factory=dict, description="Additional metadata")
