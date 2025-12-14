import uuid
from datetime import datetime
from fastapi import APIRouter, HTTPException, status, Depends
from opentelemetry import trace

from src.schemas.ui_designer import AgentRunRequest, AgentTaskResponse, UIDesignOutput
from src.orchestrator.orchestrator import Orchestrator
from src.shared_memory.storage import SharedMemory
from src.utils.logging import get_logger
from src.metrics.prometheus import (
    ui_designer_requests_total,
    ui_designer_duration_seconds,
    ui_designer_active_tasks
)


router = APIRouter(prefix="/agents", tags=["agents"])
tracer = trace.get_tracer(__name__)
logger = get_logger()


def get_orchestrator():
    return Orchestrator(shared_memory=SharedMemory())


@router.post("/ui-designer/run", response_model=AgentTaskResponse, status_code=status.HTTP_202_ACCEPTED)
async def run_ui_designer(
    request: AgentRunRequest,
    orchestrator: Orchestrator = Depends(get_orchestrator)
):
    with tracer.start_as_current_span("api.ui_designer.run") as span:
        task_id = str(uuid.uuid4())
        
        if request.idempotency_token:
            existing_task_id = orchestrator.shared_memory.get_task_by_idempotency_token(
                request.idempotency_token
            )
            if existing_task_id:
                logger.info("Idempotency token match, returning existing task", extra={
                    "task_id": existing_task_id,
                    "idempotency_token": request.idempotency_token
                })
                task_data = orchestrator.get_task_status(existing_task_id)
                if task_data:
                    return _build_task_response(task_data)
        
        span.set_attribute("api.task_id", task_id)
        span.set_attribute("api.agent", "ui_designer")
        
        logger.info("Starting UI designer task", extra={
            "task_id": task_id,
            "idempotency_token": request.idempotency_token
        })
        
        ui_designer_active_tasks.inc()
        
        try:
            with ui_designer_duration_seconds.time():
                result = await orchestrator.invoke_agent(
                    "ui_designer",
                    request.input.model_dump(),
                    task_id=task_id
                )
            
            if request.idempotency_token:
                orchestrator.shared_memory.store_idempotency_token(
                    request.idempotency_token,
                    task_id
                )
            
            ui_designer_requests_total.labels(status="success").inc()
            span.set_attribute("api.status", "success")
            
            task_data = orchestrator.get_task_status(task_id)
            return _build_task_response(task_data)
            
        except Exception as e:
            ui_designer_requests_total.labels(status="error").inc()
            span.set_attribute("api.status", "error")
            span.set_attribute("api.error", str(e))
            
            logger.error("UI designer task failed", extra={
                "task_id": task_id,
                "error": str(e)
            })
            
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Task execution failed: {str(e)}"
            )
        finally:
            ui_designer_active_tasks.dec()


@router.get("/ui-designer/{task_id}", response_model=AgentTaskResponse)
async def get_ui_designer_task(
    task_id: str,
    orchestrator: Orchestrator = Depends(get_orchestrator)
):
    with tracer.start_as_current_span("api.ui_designer.get") as span:
        span.set_attribute("api.task_id", task_id)
        
        logger.info("Retrieving task", extra={"task_id": task_id})
        
        task_data = orchestrator.get_task_status(task_id)
        
        if not task_data:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Task {task_id} not found"
            )
        
        return _build_task_response(task_data)


@router.get("/registry")
async def get_agent_registry(orchestrator: Orchestrator = Depends(get_orchestrator)):
    return orchestrator.list_available_agents()


def _build_task_response(task_data: dict) -> AgentTaskResponse:
    output = None
    if task_data.get("output"):
        try:
            output = UIDesignOutput(**task_data["output"])
        except Exception:
            pass
    
    used_fallback = False
    if output and output.metadata.get("source") == "fallback_template":
        used_fallback = True
    
    return AgentTaskResponse(
        task_id=task_data["task_id"],
        status=task_data["status"],
        output=output,
        error=task_data.get("error"),
        created_at=task_data["created_at"],
        completed_at=task_data.get("completed_at"),
        used_fallback=used_fallback
    )
