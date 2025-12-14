from __future__ import annotations

import asyncio
import json
import logging
from collections.abc import AsyncIterator

from fastapi import APIRouter, Depends, Query
from fastapi.responses import StreamingResponse

from app.agents.base import AgentError
from app.api.errors import APIError
from app.deps import get_notifier, get_orchestrator, get_task_store
from app.notifier import Notifier
from app.orchestrator import Orchestrator
from app.schemas.asset_artist import (
    AssetArtistResult,
    AssetArtistRunRequest,
    AssetArtistRunResponse,
    AssetManifest,
)
from app.schemas.shared import Status
from app.tasks import TaskStore

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/agents/asset-artist", tags=["agents"])


async def _run_task(
    *,
    orchestrator: Orchestrator,
    task_store: TaskStore,
    task_id: str,
    request: AssetArtistRunRequest,
) -> None:
    await task_store.update(task_id, status=Status.running, progress=0.01, message="running")

    try:
        manifest = await orchestrator.run(agent_name="asset-artist", task_id=task_id, request=request)
        assert isinstance(manifest, AssetManifest)
        await task_store.update(
            task_id,
            status=Status.succeeded,
            progress=1.0,
            message="done",
            result=manifest.model_dump(by_alias=True),
        )
    except AgentError as e:
        await task_store.update(task_id, status=Status.failed, progress=1.0, message="failed", error=str(e))
    except Exception as e:  # noqa: BLE001
        logger.exception("unhandled agent crash", extra={"taskId": task_id})
        await task_store.update(task_id, status=Status.failed, progress=1.0, message="failed", error=str(e))


def _sse(event: str, data: object) -> str:
    return f"event: {event}\ndata: {json.dumps(data, default=str)}\n\n"


@router.post("/run", response_model=AssetArtistRunResponse)
async def run_asset_artist(
    request: AssetArtistRunRequest,
    stream: bool = Query(default=False),
    task_store: TaskStore = Depends(get_task_store),
    orchestrator: Orchestrator = Depends(get_orchestrator),
    notifier: Notifier = Depends(get_notifier),
) -> AssetArtistRunResponse | StreamingResponse:
    task_id = await task_store.create()

    # start async work
    task = asyncio.create_task(_run_task(orchestrator=orchestrator, task_store=task_store, task_id=task_id, request=request))

    if not stream:
        return AssetArtistRunResponse(taskId=task_id)

    async def event_stream() -> AsyncIterator[str]:
        yield _sse("task", {"taskId": task_id})

        async for ev in notifier.subscribe(task_id):
            yield _sse("progress", {"taskId": ev.task_id, "progress": ev.progress, "message": ev.message})
            rec = await task_store.get(task_id)
            if rec is not None and rec.status in {Status.succeeded, Status.failed}:
                break

        await task
        rec = await task_store.get(task_id)
        if rec is None:
            yield _sse("error", {"code": "not_found", "message": "task disappeared"})
            return

        payload: dict[str, object] = {
            "taskId": task_id,
            "status": rec.status.value,
            "progress": rec.progress,
            "message": rec.message,
        }
        if rec.result is not None:
            payload["manifest"] = rec.result
        if rec.error is not None:
            payload["error"] = rec.error

        yield _sse("result", payload)

    return StreamingResponse(event_stream(), media_type="text/event-stream")


@router.get("/{task_id}", response_model=AssetArtistResult)
async def get_asset_artist_task(
    task_id: str,
    task_store: TaskStore = Depends(get_task_store),
) -> AssetArtistResult:
    rec = await task_store.get(task_id)
    if rec is None:
        raise APIError(status_code=404, code="not_found", message="unknown taskId")

    manifest: AssetManifest | None = None
    if rec.result is not None:
        manifest = AssetManifest.model_validate(rec.result)

    return AssetArtistResult(
        taskId=task_id,
        status=rec.status,
        progress=rec.progress,
        message=rec.message,
        manifest=manifest,
        error=rec.error,
    )
