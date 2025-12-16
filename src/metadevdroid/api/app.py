from __future__ import annotations

import uuid
from functools import lru_cache

from fastapi import Depends, FastAPI

from ..llm import NoopLLM
from ..memory.shared import SharedMemory
from ..orchestrator import Orchestrator
from .schemas import DevOpsShipRequest, DevOpsShipResponse


@lru_cache(maxsize=1)
def get_shared_memory() -> SharedMemory:
    return SharedMemory.from_env()


@lru_cache(maxsize=1)
def get_llm() -> NoopLLM:
    return NoopLLM()


def get_orchestrator(
    memory: SharedMemory = Depends(get_shared_memory),
    llm=Depends(get_llm),
) -> Orchestrator:
    return Orchestrator(memory=memory, llm=llm)


app = FastAPI(title="metadevdroid")


@app.post("/agents/devops/ship", response_model=DevOpsShipResponse)
def devops_ship(
    req: DevOpsShipRequest,
    orch: Orchestrator = Depends(get_orchestrator),
) -> DevOpsShipResponse:
    run_id = req.run_id or str(uuid.uuid4())
    result = orch.ship_android_release(
        run_id=run_id,
        app_spec=req.app_spec,
        force_rerun_qa=req.force_rerun_qa,
    )
    return DevOpsShipResponse(**result)
