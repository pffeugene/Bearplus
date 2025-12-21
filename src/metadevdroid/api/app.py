"""Main FastAPI application factory."""

from fastapi import FastAPI

from metadevdroid.config import get_settings
from metadevdroid.api.overseer import router as overseer_router
from metadevdroid.api.orchestration import router as orchestration_router
from metadevdroid.agents import configure_structured_logging


def create_app() -> FastAPI:
    """Create and configure the FastAPI application."""
    
    # Configure structured logging
    configure_structured_logging()
    
    settings = get_settings()

    app = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        debug=settings.debug,
    )

    # Include API routers
    app.include_router(overseer_router)
    app.include_router(orchestration_router)

    @app.get("/health")
    def health_check() -> dict:
        """Health check endpoint."""
        return {"status": "ok"}

    @app.get("/")
    def root() -> dict:
        """Root endpoint."""
        return {"message": f"Welcome to {settings.app_name}"}

    return app
