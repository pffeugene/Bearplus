"""Overseer Agent API endpoints."""

import logging
from typing import Any, Dict, List, Optional
from uuid import UUID

from fastapi import APIRouter, HTTPException, BackgroundTasks
from pydantic import BaseModel, Field

from metadevdroid.agents import OverseerAgent, EvaluationContext
from metadevdroid.memory import get_shared_memory

logger = logging.getLogger(__name__)

# Create router
router = APIRouter(prefix="/agents/overseer", tags=["overseer"])


class EvaluateRequest(BaseModel):
    """Request model for agent evaluation."""

    task_id: str = Field(..., description="Task ID to evaluate")
    agent_type: str = Field(..., description="Type of agent that was executed")
    artifacts: Dict[str, Any] = Field(..., description="Artifacts to evaluate")
    metadata: Optional[Dict[str, Any]] = Field(
        default_factory=dict, description="Additional metadata"
    )
    rubric_id: Optional[UUID] = Field(
        default=None, description="Specific rubric to use for evaluation"
    )


class EvaluationResponse(BaseModel):
    """Response model for evaluation requests."""

    evaluation_id: UUID
    task_id: str
    status: str
    message: str


class EvaluationReportResponse(BaseModel):
    """Response model for evaluation reports."""

    id: UUID
    task_id: str
    agent_type: str
    overall_score: float
    dimension_scores: List[Dict[str, Any]]
    corrective_actions: List[Dict[str, Any]]
    artifacts_evaluated: List[str]
    evaluation_metadata: Dict[str, Any]
    created_at: str
    completed_at: Optional[str] = None


class MetricsResponse(BaseModel):
    """Response model for evaluation metrics."""

    total_evaluations: int
    average_score: float
    evaluations_per_pipeline: Dict[str, int]
    remediation_count: int
    low_quality_count: int


@router.post("/evaluate", response_model=EvaluationResponse)
async def evaluate_agent(
    request: EvaluateRequest,
    background_tasks: BackgroundTasks,
) -> EvaluationResponse:
    """Trigger evaluation of an agent run."""
    
    try:
        shared_memory = get_shared_memory()
        
        # Create evaluation context
        context = EvaluationContext(
            task_id=request.task_id,
            agent_type=request.agent_type,
            artifacts=request.artifacts,
            metadata=request.metadata,
        )
        
        # Get or create overseer agent (in real implementation, this would be injected)
        # For now, we'll create a mock LLM
        from langchain.llms.fake import FakeListLanguageModel
        
        llm = FakeListLanguageModel(responses=["Evaluation completed successfully"])
        overseer = OverseerAgent(llm=llm, shared_memory=shared_memory)
        
        # Run evaluation in background task
        async def run_evaluation():
            try:
                report = await overseer.evaluate_agent_run(context)
                logger.info(f"Evaluation completed for task {request.task_id}")
            except Exception as e:
                logger.error(f"Evaluation failed for task {request.task_id}: {e}")
        
        background_tasks.add_task(run_evaluation)
        
        return EvaluationResponse(
            evaluation_id=UUID("12345678-1234-1234-1234-123456789abc"),  # Mock ID
            task_id=request.task_id,
            status="started",
            message="Evaluation started successfully",
        )
        
    except Exception as e:
        logger.error(f"Failed to start evaluation: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/{task_id}", response_model=EvaluationReportResponse)
async def get_evaluation_report(task_id: str) -> EvaluationReportResponse:
    """Get evaluation report for a specific task."""
    
    try:
        shared_memory = get_shared_memory()
        
        # Get evaluation reports for the task
        reports = shared_memory.get_evaluation_reports_by_task(task_id)
        
        if not reports:
            raise HTTPException(status_code=404, detail=f"No evaluation found for task {task_id}")
        
        # Get the most recent report
        report = reports[0]
        
        return EvaluationReportResponse(
            id=report.id,
            task_id=report.task_id,
            agent_type=report.agent_type,
            overall_score=report.overall_score,
            dimension_scores=[
                {
                    "dimension_name": ds.dimension_name,
                    "score": ds.score,
                    "reasoning": ds.reasoning,
                    "evidence": ds.evidence,
                }
                for ds in report.dimension_scores
            ],
            corrective_actions=[
                {
                    "action_type": ca.action_type,
                    "description": ca.description,
                    "priority": ca.priority,
                    "parameters": ca.parameters,
                }
                for ca in report.corrective_actions
            ],
            artifacts_evaluated=report.artifacts_evaluated,
            evaluation_metadata=report.evaluation_metadata,
            created_at=report.created_at.isoformat(),
            completed_at=report.completed_at.isoformat() if report.completed_at else None,
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to get evaluation report: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/history", response_model=List[EvaluationReportResponse])
async def get_evaluation_history(
    agent_type: Optional[str] = None,
    limit: int = 50,
    offset: int = 0,
) -> List[EvaluationReportResponse]:
    """Get paginated evaluation history."""
    
    try:
        shared_memory = get_shared_memory()
        
        # Get evaluation reports
        reports = shared_memory.get_evaluation_history(
            agent_type=agent_type,
            limit=limit,
            offset=offset,
        )
        
        # Convert to response format
        response_reports = []
        for report in reports:
            response_reports.append(
                EvaluationReportResponse(
                    id=report.id,
                    task_id=report.task_id,
                    agent_type=report.agent_type,
                    overall_score=report.overall_score,
                    dimension_scores=[
                        {
                            "dimension_name": ds.dimension_name,
                            "score": ds.score,
                            "reasoning": ds.reasoning,
                            "evidence": ds.evidence,
                        }
                        for ds in report.dimension_scores
                    ],
                    corrective_actions=[
                        {
                            "action_type": ca.action_type,
                            "description": ca.description,
                            "priority": ca.priority,
                            "parameters": ca.parameters,
                        }
                        for ca in report.corrective_actions
                    ],
                    artifacts_evaluated=report.artifacts_evaluated,
                    evaluation_metadata=report.evaluation_metadata,
                    created_at=report.created_at.isoformat(),
                    completed_at=report.completed_at.isoformat() if report.completed_at else None,
                )
            )
        
        return response_reports
        
    except Exception as e:
        logger.error(f"Failed to get evaluation history: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/metrics", response_model=MetricsResponse)
async def get_evaluation_metrics(agent_type: Optional[str] = None) -> MetricsResponse:
    """Get evaluation metrics and statistics."""
    
    try:
        shared_memory = get_shared_memory()
        
        # Get metrics from shared memory
        metrics = shared_memory.get_evaluation_metrics(agent_type=agent_type)
        
        return MetricsResponse(
            total_evaluations=metrics["total_evaluations"],
            average_score=metrics["average_score"],
            evaluations_per_pipeline=metrics["evaluations_per_pipeline"],
            remediation_count=metrics["remediation_count"],
            low_quality_count=metrics["low_quality_count"],
        )
        
    except Exception as e:
        logger.error(f"Failed to get evaluation metrics: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/rubrics")
async def get_evaluation_rubrics() -> List[Dict[str, Any]]:
    """Get available evaluation rubrics."""
    
    try:
        shared_memory = get_shared_memory()
        
        # Get all rubrics
        rubrics = shared_memory.get_evaluation_rubrics()
        
        # Convert to response format
        response_rubrics = []
        for rubric in rubrics:
            response_rubrics.append({
                "id": str(rubric.id),
                "name": rubric.name,
                "description": rubric.description,
                "version": rubric.version,
                "dimensions": [
                    {
                        "name": d.name,
                        "description": d.description,
                        "weight": d.weight,
                        "scoring_rubric": d.scoring_rubric,
                        "thresholds": d.thresholds,
                    }
                    for d in rubric.dimensions
                ],
                "created_at": rubric.created_at.isoformat(),
                "updated_at": rubric.updated_at.isoformat(),
            })
        
        return response_rubrics
        
    except Exception as e:
        logger.error(f"Failed to get evaluation rubrics: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/evaluate/manual/{task_id}", response_model=EvaluationReportResponse)
async def evaluate_task_manually(task_id: str) -> EvaluationReportResponse:
    """Manually trigger evaluation of a completed task."""
    
    try:
        shared_memory = get_shared_memory()
        
        # Get run metadata
        run_metadata = shared_memory.get_run_metadata(task_id)
        if not run_metadata:
            raise HTTPException(
                status_code=404, 
                detail=f"No run metadata found for task {task_id}"
            )
        
        # Get artifacts
        artifacts = {}
        for artifact_id in run_metadata.artifacts:
            artifact = shared_memory.get_artifact(artifact_id)
            if artifact:
                artifacts[artifact_id] = artifact
        
        # Create evaluation context
        context = EvaluationContext(
            task_id=task_id,
            agent_type=run_metadata.agent_type,
            artifacts=artifacts,
            metadata={
                "input_parameters": run_metadata.input_parameters,
                "output_summary": run_metadata.output_summary,
                "manual_trigger": True,
            },
        )
        
        # Create overseer agent (using mock LLM for now)
        from langchain.llms.fake import FakeListLanguageModel
        llm = FakeListLanguageModel(responses=["Manual evaluation completed"])
        overseer = OverseerAgent(llm=llm, shared_memory=shared_memory)
        
        # Run evaluation
        report = await overseer.evaluate_agent_run(context)
        
        # Convert to response format
        return EvaluationReportResponse(
            id=report.id,
            task_id=report.task_id,
            agent_type=report.agent_type,
            overall_score=report.overall_score,
            dimension_scores=[
                {
                    "dimension_name": ds.dimension_name,
                    "score": ds.score,
                    "reasoning": ds.reasoning,
                    "evidence": ds.evidence,
                }
                for ds in report.dimension_scores
            ],
            corrective_actions=[
                {
                    "action_type": ca.action_type,
                    "description": ca.description,
                    "priority": ca.priority,
                    "parameters": ca.parameters,
                }
                for ca in report.corrective_actions
            ],
            artifacts_evaluated=report.artifacts_evaluated,
            evaluation_metadata=report.evaluation_metadata,
            created_at=report.created_at.isoformat(),
            completed_at=report.completed_at.isoformat() if report.completed_at else None,
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to manually evaluate task {task_id}: {e}")
        raise HTTPException(status_code=500, detail=str(e))