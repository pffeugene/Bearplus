from __future__ import annotations

import logging

from fastapi import Depends, FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, Response
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest

from app.api.agents import router as asset_artist_router
from app.api.errors import APIError, api_error_handler
from app.deps import get_diffusion, get_llm, get_storage
from app.diffusion import DiffusionClient
from app.llm import LLMClient
from app.logging_config import configure_logging
from app.schemas.shared import APIErrorEnvelope, ErrorResponse
from app.storage import ObjectStorage

logger = logging.getLogger(__name__)


def create_app() -> FastAPI:
    configure_logging()

    app = FastAPI(title="Asset Artist Agent")

    app.include_router(asset_artist_router)

    @app.exception_handler(APIError)
    async def _handle_api_error(request: Request, exc: APIError) -> JSONResponse:
        return await api_error_handler(request, exc)

    @app.exception_handler(RequestValidationError)
    async def _handle_validation_error(_: Request, exc: RequestValidationError) -> JSONResponse:
        payload = APIErrorEnvelope(
            error=ErrorResponse(code="validation_error", message="invalid request", details=exc.errors())
        )
        return JSONResponse(status_code=422, content=payload.model_dump())

    @app.get("/metrics")
    async def metrics() -> Response:
        return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)

    @app.get("/healthz")
    async def healthz() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/readyz")
    async def readyz(
        llm: LLMClient = Depends(get_llm),
        diffusion: DiffusionClient | None = Depends(get_diffusion),
        storage: ObjectStorage = Depends(get_storage),
    ) -> JSONResponse:
        llm_ok = await llm.health()
        diffusion_ok = await diffusion.health() if diffusion is not None else False
        storage_ok = await storage.health()

        ok = llm_ok and diffusion_ok and storage_ok
        status_code = 200 if ok else 503
        return JSONResponse(
            status_code=status_code,
            content={
                "status": "ok" if ok else "degraded",
                "dependencies": {
                    "llm": llm_ok,
                    "diffusion": diffusion_ok,
                    "objectStorage": storage_ok,
                },
            },
        )

    return app


app = create_app()
