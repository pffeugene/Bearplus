"""FastAPI routes for QA agent operations."""

from fastapi import APIRouter, HTTPException, BackgroundTasks, Depends
from pydantic import BaseModel, Field
from typing import Dict, List, Optional, Any
import uuid
import logging

from ..memory.shared_memory import SharedMemory
from ..agents.qa import QAEngineerAgent, QAConfiguration, TestType, CoverageLevel


logger = logging.getLogger(__name__)
router = APIRouter(prefix="/agents/qa", tags=["qa-agent"])


# Pydantic models for API requests/responses

class EngineerArtifact(BaseModel):
    """Engineer artifact for QA analysis."""
    artifact_type: str
    content: Dict[str, Any]
    module_path: Optional[str] = None
    metadata: Optional[Dict[str, Any]] = None


class QAValidationRequest(BaseModel):
    """Request model for QA validation."""
    target_module: str = Field(..., description="Target module to generate tests for")
    coverage_level: str = Field(default="standard", description="Coverage level: basic, standard, comprehensive")
    test_types: List[str] = Field(default=["unit"], description="Types of tests to generate")
    engineer_artifacts: Dict[str, EngineerArtifact] = Field(..., description="Engineer artifacts to analyze")
    generate_code_snippets: bool = Field(default=True, description="Whether to generate test code snippets")
    produce_bug_reports: bool = Field(default=True, description="Whether to produce bug reports")
    similarity_threshold: float = Field(default=0.8, description="Similarity threshold for failure detection")


class QAValidationResponse(BaseModel):
    """Response model for QA validation."""
    test_plan_id: str
    status: str
    test_cases_count: int
    code_snippets_generated: int
    bug_reports_count: int
    execution_time_ms: int
    test_plan: Dict[str, Any]
    code_snippets: Dict[str, str]
    bug_reports: List[Dict[str, Any]]


class TestMatrixSummaryResponse(BaseModel):
    """Response model for test matrix summary."""
    total_tests: int
    by_type: Dict[str, int]
    by_status: Dict[str, int]
    by_coverage: Dict[str, int]
    recent_failures: List[Dict[str, Any]]
    storage_health: Dict[str, str]


class SimilarFailuresRequest(BaseModel):
    """Request model for similar failure search."""
    failure_description: str
    module_path: Optional[str] = None
    test_type: Optional[str] = None
    limit: int = Field(default=5, description="Maximum number of results")


class SimilarFailuresResponse(BaseModel):
    """Response model for similar failure search."""
    similar_failures: List[Dict[str, Any]]
    search_query: str
    results_count: int


class AlertsResponse(BaseModel):
    """Response model for alerts."""
    alerts: List[Dict[str, Any]]
    total_count: int
    by_priority: Dict[str, int]


class TestExecutionUpdate(BaseModel):
    """Request model for test execution updates."""
    test_id: str
    execution_id: str
    status: str
    duration_ms: Optional[int] = None
    error_message: Optional[str] = None
    stack_trace: Optional[str] = None
    failure_details: Optional[Dict[str, Any]] = None


# Dependency to get shared memory instance
async def get_shared_memory() -> SharedMemory:
    """Dependency to get shared memory instance."""
    # In a real application, this would be injected via FastAPI's dependency injection
    # For now, create a new instance
    return SharedMemory()


# Dependency to get QA agent instance
async def get_qa_agent(shared_memory: SharedMemory = Depends(get_shared_memory)) -> QAEngineerAgent:
    """Dependency to get QA agent instance."""
    return QAEngineerAgent(shared_memory)


@router.post("/validate", response_model=QAValidationResponse)
async def validate_qa_pipeline(
    request: QAValidationRequest,
    background_tasks: BackgroundTasks,
    qa_agent: QAEngineerAgent = Depends(get_qa_agent),
):
    """Execute QA validation pipeline.
    
    This endpoint:
    1. Analyzes engineer artifacts
    2. Generates comprehensive test plans
    3. Creates test code snippets
    4. Produces bug reports
    5. Stores results in shared memory
    6. Returns structured findings
    """
    try:
        import time
        start_time = time.time()
        
        logger.info(f"Starting QA validation for module: {request.target_module}")
        
        # Validate request parameters
        try:
            coverage_level = CoverageLevel(request.coverage_level)
        except ValueError:
            raise HTTPException(
                status_code=400,
                detail=f"Invalid coverage level: {request.coverage_level}. Must be one of: basic, standard, comprehensive"
            )
        
        test_types = []
        for test_type_str in request.test_types:
            try:
                test_types.append(TestType(test_type_str))
            except ValueError:
                raise HTTPException(
                    status_code=400,
                    detail=f"Invalid test type: {test_type_str}. Must be one of: unit, integration, ui"
                )
        
        # Prepare engineer artifacts
        engineer_artifacts = {}
        for key, artifact in request.engineer_artifacts.items():
            engineer_artifacts[key] = {
                'type': artifact.artifact_type,
                'content': artifact.content,
                'module_path': artifact.module_path,
                'metadata': artifact.metadata or {},
            }
        
        # Create QA configuration
        qa_config = QAConfiguration(
            target_module=request.target_module,
            coverage_level=coverage_level,
            test_types=test_types,
            engineer_artifacts=engineer_artifacts,
            generate_code_snippets=request.generate_code_snippets,
            produce_bug_reports=request.produce_bug_reports,
            similarity_threshold=request.similarity_threshold,
        )
        
        # Execute QA pipeline
        qa_results = await qa_agent.execute_qa_pipeline(qa_config)
        
        # Calculate execution time
        execution_time_ms = int((time.time() - start_time) * 1000)
        
        # Extract results
        test_plan = qa_results.get('test_plan', {})
        code_snippets = qa_results.get('code_snippets', {})
        bug_reports = qa_results.get('bug_reports', [])
        
        # Background task to update storage with execution summary
        background_tasks.add_task(
            _log_execution_summary,
            request.target_module,
            len(test_plan.get('test_cases', [])),
            len(code_snippets),
            len(bug_reports),
            execution_time_ms
        )
        
        response = QAValidationResponse(
            test_plan_id=test_plan.get('test_id', ''),
            status="completed",
            test_cases_count=len(test_plan.get('test_cases', [])),
            code_snippets_generated=len(code_snippets),
            bug_reports_count=len(bug_reports),
            execution_time_ms=execution_time_ms,
            test_plan=test_plan,
            code_snippets=code_snippets,
            bug_reports=bug_reports,
        )
        
        logger.info(f"QA validation completed successfully in {execution_time_ms}ms")
        return response
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error in QA validation: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"QA validation failed: {str(e)}"
        )


@router.get("/test-matrix/summary", response_model=TestMatrixSummaryResponse)
async def get_test_matrix_summary(
    shared_memory: SharedMemory = Depends(get_shared_memory),
):
    """Get comprehensive test matrix summary."""
    try:
        summary = await shared_memory.generate_test_matrix_report()
        
        # Format the response
        response = TestMatrixSummaryResponse(
            total_tests=summary.get('test_matrix', {}).get('total_tests', 0),
            by_type=summary.get('test_matrix', {}).get('by_type', {}),
            by_status=summary.get('test_matrix', {}).get('by_status', {}),
            by_coverage=summary.get('test_matrix', {}).get('by_coverage', {}),
            recent_failures=summary.get('test_matrix', {}).get('recent_failures', []),
            storage_health=summary.get('storage_systems', {}),
        )
        
        logger.info("Test matrix summary retrieved successfully")
        return response
        
    except Exception as e:
        logger.error(f"Error getting test matrix summary: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Failed to get test matrix summary: {str(e)}"
        )


@router.post("/failures/similar", response_model=SimilarFailuresResponse)
async def find_similar_failures(
    request: SimilarFailuresRequest,
    qa_agent: QAEngineerAgent = Depends(get_qa_agent),
):
    """Find similar test failures using embeddings."""
    try:
        similar_failures = await qa_agent.find_similar_failures(
            failure_description=request.failure_description,
            module_path=request.module_path,
        )
        
        # Filter by test type if specified
        if request.test_type:
            similar_failures = [
                failure for failure in similar_failures
                if failure.get('metadata', {}).get('test_type') == request.test_type
            ]
        
        # Limit results
        similar_failures = similar_failures[:request.limit]
        
        response = SimilarFailuresResponse(
            similar_failures=similar_failures,
            search_query=request.failure_description,
            results_count=len(similar_failures),
        )
        
        logger.info(f"Found {len(similar_failures)} similar failures")
        return response
        
    except Exception as e:
        logger.error(f"Error finding similar failures: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Failed to find similar failures: {str(e)}"
        )


@router.get("/alerts", response_model=AlertsResponse)
async def get_qa_alerts(
    priority: Optional[str] = None,
    limit: int = 20,
    shared_memory: SharedMemory = Depends(get_shared_memory),
):
    """Get QA alerts from Redis storage."""
    try:
        from ..memory.redis_storage import AlertPriority
        
        # Parse priority filter
        priority_filter = None
        if priority:
            try:
                priority_filter = AlertPriority(priority)
            except ValueError:
                raise HTTPException(
                    status_code=400,
                    detail=f"Invalid priority: {priority}. Must be one of: low, medium, high, critical"
                )
        
        # Get alerts
        alerts = await shared_memory.get_recent_alerts(
            priority=priority_filter,
            limit=limit
        )
        
        # Count by priority
        by_priority = {}
        for alert in alerts:
            priority = alert.get('priority', 'unknown')
            by_priority[priority] = by_priority.get(priority, 0) + 1
        
        response = AlertsResponse(
            alerts=alerts,
            total_count=len(alerts),
            by_priority=by_priority,
        )
        
        logger.info(f"Retrieved {len(alerts)} QA alerts")
        return response
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting QA alerts: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Failed to get QA alerts: {str(e)}"
        )


@router.post("/test-execution/update")
async def update_test_execution(
    execution_update: TestExecutionUpdate,
    shared_memory: SharedMemory = Depends(get_shared_memory),
):
    """Update test execution results."""
    try:
        success = await shared_memory.update_test_execution_with_failures(
            test_id=execution_update.test_id,
            execution_id=execution_update.execution_id,
            status=execution_update.status,
            duration_ms=execution_update.duration_ms,
            error_message=execution_update.error_message,
            stack_trace=execution_update.stack_trace,
            failure_details=execution_update.failure_details,
        )
        
        if not success:
            raise HTTPException(
                status_code=400,
                detail="Failed to update test execution"
            )
        
        logger.info(f"Updated test execution: {execution_update.test_id} - {execution_update.status}")
        return {"status": "updated", "test_id": execution_update.test_id}
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error updating test execution: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Failed to update test execution: {str(e)}"
        )


@router.get("/test/{test_id}")
async def get_test_entry(
    test_id: str,
    shared_memory: SharedMemory = Depends(get_shared_memory),
):
    """Get a specific test entry."""
    try:
        test_entry = shared_memory.get_test_entry(test_id)
        
        if not test_entry:
            raise HTTPException(
                status_code=404,
                detail=f"Test entry not found: {test_id}"
            )
        
        logger.info(f"Retrieved test entry: {test_id}")
        return test_entry
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting test entry {test_id}: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Failed to get test entry: {str(e)}"
        )


@router.get("/tests/module/{module_path}")
async def get_tests_by_module(
    module_path: str,
    shared_memory: SharedMemory = Depends(get_shared_memory),
):
    """Get all tests for a specific module."""
    try:
        tests = shared_memory.get_tests_by_module(module_path)
        
        logger.info(f"Retrieved {len(tests)} tests for module: {module_path}")
        return {
            "module_path": module_path,
            "tests": tests,
            "count": len(tests)
        }
        
    except Exception as e:
        logger.error(f"Error getting tests for module {module_path}: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Failed to get tests for module: {str(e)}"
        )


# Background task function
async def _log_execution_summary(
    target_module: str,
    test_cases_count: int,
    code_snippets_count: int,
    bug_reports_count: int,
    execution_time_ms: int,
):
    """Background task to log execution summary."""
    logger.info(
        f"QA Pipeline Summary - Module: {target_module}, "
        f"Test Cases: {test_cases_count}, "
        f"Code Snippets: {code_snippets_count}, "
        f"Bug Reports: {bug_reports_count}, "
        f"Execution Time: {execution_time_ms}ms"
    )