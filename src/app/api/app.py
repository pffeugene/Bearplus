from __future__ import annotations

from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest
from starlette.exceptions import HTTPException
from starlette.responses import Response

from app.api.errors import (
    ApiError,
    api_error_handler,
    http_exception_handler,
    internal_error_handler,
    request_validation_error_handler,
)
from app.api.routes.monetization import router as monetization_router
from app.observability.logging import configure_json_logging


def create_app() -> FastAPI:
    configure_json_logging()

    app = FastAPI(title="Agent Orchestrator")

    app.add_exception_handler(RequestValidationError, request_validation_error_handler)
    app.add_exception_handler(ApiError, api_error_handler)
    app.add_exception_handler(HTTPException, http_exception_handler)
    app.add_exception_handler(Exception, internal_error_handler)

    app.include_router(monetization_router)

    @app.get("/metrics")
    def metrics() -> Response:
        return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)

    @app.get("/health")
    def health() -> dict:
        return {"status": "ok"}

    return app
