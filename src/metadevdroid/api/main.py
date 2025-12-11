from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI

from metadevdroid.api.routes import auth as auth_routes
from metadevdroid.api.routes import health as health_routes
from metadevdroid.api.routes import pipelines as pipelines_routes
from metadevdroid.api.routes import projects as projects_routes
from metadevdroid.api.settings import Settings
from metadevdroid.core.system_state import SystemState

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = Settings()
    system_state = SystemState(settings=settings)

    await system_state.startup()
    app.state.system_state = system_state

    yield

    await system_state.shutdown()


app = FastAPI(
    title="MetadevDroid API",
    version="0.1.0",
    lifespan=lifespan,
)

app.include_router(health_routes.router)
app.include_router(auth_routes.router)
app.include_router(projects_routes.router)
app.include_router(pipelines_routes.router)
