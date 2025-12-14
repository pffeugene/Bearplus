from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends

from app.api.errors import ApiError
from app.orchestrator.orchestrator import Orchestrator
from app.runtime.task_manager import TaskManager, TaskStatus
from app.shared_memory.contracts import MonetizationInput


router = APIRouter(prefix="/agents/monetization", tags=["monetization"])


def get_orchestrator() -> Orchestrator:  # pragma: no cover (overridden in tests)
    raise RuntimeError("Orchestrator dependency not configured")


def get_task_manager() -> TaskManager:  # pragma: no cover (overridden in tests)
    raise RuntimeError("TaskManager dependency not configured")


@router.post("/run", status_code=202)
async def run_monetization(
    input_data: MonetizationInput,
    orchestrator: Orchestrator = Depends(get_orchestrator),
    task_manager: TaskManager = Depends(get_task_manager),
) -> dict:
    task_id = str(uuid.uuid4())
    await task_manager.create(task_id)

    async def _job() -> dict:
        out = await orchestrator.run_business_viability_check(input_data)
        return out.model_dump()

    await task_manager.run_async(task_id, _job)
    return {"taskId": task_id, "status": TaskStatus.running.value}


@router.get("/{task_id}")
async def get_monetization_task(
    task_id: str,
    task_manager: TaskManager = Depends(get_task_manager),
) -> dict:
    record = await task_manager.get(task_id)
    if not record:
        raise ApiError(status_code=404, code="TASK_NOT_FOUND", message="Unknown taskId")

    payload: dict = {"taskId": task_id, "status": record.status.value}
    if record.status == TaskStatus.succeeded:
        payload["result"] = record.result
    if record.status == TaskStatus.failed:
        payload["error"] = record.error
    return payload
