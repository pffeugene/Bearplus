"""Data schemas for evaluation and memory storage."""

from datetime import datetime
from typing import Any, Dict, List, Optional, Union
from uuid import UUID, uuid4

from pydantic import BaseModel, Field


class EvaluationDimension(BaseModel):
    """Evaluation dimension with scoring criteria."""

    name: str = Field(description="Dimension name (e.g., 'code_quality', 'functionality')")
    description: str = Field(description="Detailed description of what this dimension measures")
    weight: float = Field(default=1.0, ge=0.0, le=1.0, description="Weight in overall score")
    scoring_rubric: Dict[str, float] = Field(
        description="Score mapping (e.g., {'excellent': 1.0, 'good': 0.8, 'poor': 0.4})"
    )
    thresholds: Dict[str, float] = Field(
        default_factory=dict,
        description="Quality thresholds (e.g., {'critical': 0.5, 'warning': 0.7, 'good': 0.8})"
    )


class EvaluationRubric(BaseModel):
    """Complete evaluation rubric with multiple dimensions."""

    id: UUID = Field(default_factory=uuid4, description="Unique rubric identifier")
    name: str = Field(description="Human-readable name")
    description: str = Field(description="Detailed description")
    dimensions: List[EvaluationDimension] = Field(
        default_factory=list, description="Evaluation dimensions"
    )
    version: str = Field(default="1.0", description="Rubric version")
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)

    class Config:
        json_encoders = {UUID: str}


class CorrectiveAction(BaseModel):
    """Corrective action recommendation."""

    id: UUID = Field(default_factory=uuid4)
    action_type: str = Field(description="Type of action (e.g., 'update_sop', 'retrain_agent')")
    description: str = Field(description="Detailed action description")
    priority: str = Field(description="Priority level: low, medium, high, critical")
    parameters: Dict[str, Any] = Field(
        default_factory=dict, description="Action-specific parameters"
    )
    created_at: datetime = Field(default_factory=datetime.utcnow)


class EvaluationResult(BaseModel):
    """Individual dimension evaluation result."""

    dimension_name: str
    score: float = Field(ge=0.0, le=1.0)
    reasoning: str = Field(description="LLM reasoning for the score")
    evidence: List[str] = Field(
        default_factory=list, description="Evidence from artifacts"
    )
    timestamp: datetime = Field(default_factory=datetime.utcnow)


class EvaluationReport(BaseModel):
    """Complete evaluation report for an agent run."""

    id: UUID = Field(default_factory=uuid4)
    task_id: str = Field(description="Associated task/run ID")
    agent_type: str = Field(description="Type of agent evaluated")
    rubric_id: UUID = Field(description="Evaluation rubric used")
    overall_score: float = Field(ge=0.0, le=1.0, description="Weighted overall score")
    dimension_scores: List[EvaluationResult] = Field(
        default_factory=list, description="Per-dimension scores"
    )
    corrective_actions: List[CorrectiveAction] = Field(
        default_factory=list, description="Recommended actions"
    )
    artifacts_evaluated: List[str] = Field(
        default_factory=list, description="Artifacts that were evaluated"
    )
    evaluation_metadata: Dict[str, Any] = Field(
        default_factory=dict, description="Additional metadata"
    )
    created_at: datetime = Field(default_factory=datetime.utcnow)
    completed_at: Optional[datetime] = None

    class Config:
        json_encoders = {UUID: str}


class RunMetadata(BaseModel):
    """Metadata for agent runs."""

    id: UUID = Field(default_factory=uuid4)
    task_id: str
    agent_type: str
    start_time: datetime
    end_time: Optional[datetime] = None
    status: str = Field(description="running, completed, failed, timeout")
    artifacts: List[str] = Field(
        default_factory=list, description="Generated artifact IDs"
    )
    input_parameters: Dict[str, Any] = Field(default_factory=dict)
    output_summary: Dict[str, Any] = Field(default_factory=dict)
    error_info: Optional[Dict[str, Any]] = None
    created_at: datetime = Field(default_factory=datetime.utcnow)

    class Config:
        json_encoders = {UUID: str}


class SOPUpdate(BaseModel):
    """Standard Operating Procedure update."""

    id: UUID = Field(default_factory=uuid4)
    sop_name: str = Field(description="Name of SOP to update")
    update_type: str = Field(description="Type of update: add, modify, remove")
    content: str = Field(description="SOP content or patch")
    rationale: str = Field(description="Why this update was made")
    evaluation_report_id: UUID = Field(description="Report that triggered this update")
    applied: bool = Field(default=False)
    created_at: datetime = Field(default_factory=datetime.utcnow)
    applied_at: Optional[datetime] = None

    class Config:
        json_encoders = {UUID: str}