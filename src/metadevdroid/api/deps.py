from __future__ import annotations

from typing import Annotated

from fastapi import Depends, Request

from metadevdroid.core.system_state import SystemState


async def get_system_state(request: Request) -> SystemState:
    state = getattr(request.app.state, "system_state", None)
    if state is None:
        raise RuntimeError("System state not initialized")
    return state


SystemStateDep = Annotated[SystemState, Depends(get_system_state)]
