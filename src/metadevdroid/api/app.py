from __future__ import annotations

import json
import uuid
from typing import AsyncIterator

from fastapi import Depends, FastAPI
from fastapi.responses import StreamingResponse

from metadevdroid.api.schemas import ArchitectDesignRequest, ArchitectDesignResponse
from metadevdroid.config import get_settings
from metadevdroid.llm.ollama import OllamaLLM
from metadevdroid.orchestrator import Orchestrator
from metadevdroid.shared_memory import MEMORY_KEYS, SharedMemory
from metadevdroid.storage.cache import default_cache
from metadevdroid.storage.services import RuntimeServices
from metadevdroid.storage.sqlite_store import SqliteArtifactStore
from metadevdroid.storage.vector_store import default_vector_store


def get_services() -> RuntimeServices:
    settings = get_settings()
    artifact_store = SqliteArtifactStore(db_path=settings.sqlite_path)
    vector_store = default_vector_store(db_path=settings.sqlite_path)
    cache = default_cache()
    llm = OllamaLLM()
    return RuntimeServices(artifact_store=artifact_store, vector_store=vector_store, cache=cache, llm=llm)


def get_orchestrator(services: RuntimeServices = Depends(get_services)) -> Orchestrator:
    return Orchestrator.default(services=services)


app = FastAPI(title="metadevdroid")


@app.post("/agents/architect/design", response_model=ArchitectDesignResponse)
async def architect_design(
    req: ArchitectDesignRequest,
    stream: bool = False,
    orchestrator: Orchestrator = Depends(get_orchestrator),
) -> ArchitectDesignResponse | StreamingResponse:
    run_id = req.run_id or str(uuid.uuid4())
    memory = SharedMemory()
    if req.market_outputs is not None:
        memory.set(MEMORY_KEYS.market_outputs, req.market_outputs)

    if not stream:
        result = await orchestrator.run(run_id=run_id, memory=memory, targets=["architect"])
        payload = result["architect"]
        return ArchitectDesignResponse(run_id=run_id, **payload)

    async def _events() -> AsyncIterator[bytes]:
        result = await orchestrator.run(run_id=run_id, memory=memory, targets=["architect"])
        payload = {"run_id": run_id, **result["architect"]}
        yield (json.dumps({"event": "done", "data": payload}) + "\n").encode("utf-8")

    return StreamingResponse(_events(), media_type="application/x-ndjson")
