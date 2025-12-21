"""Main FastAPI application factory."""

from fastapi import FastAPI

from metadevdroid.config import get_settings


def create_app() -> FastAPI:
    """Create and configure the FastAPI application."""
    settings = get_settings()

    app = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        debug=settings.debug,
    )

    @app.get("/health")
    def health_check() -> dict:
        """Health check endpoint."""
        return {"status": "ok"}

    @app.get("/")
    def root() -> dict:
        """Root endpoint."""
        return {"message": f"Welcome to {settings.app_name}"}

    return app
