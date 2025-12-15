"""FastAPI application factory."""
from contextlib import asynccontextmanager
from datetime import datetime

from fastapi import FastAPI, Request, status
from fastapi.responses import JSONResponse

from app.config import Settings, get_settings
from app.database import close_db, init_db
from app.errors import APIError
from app.logging import get_logger, setup_logging
from app.routes import agent_runs, artifacts, health, metrics, orchestration, projects
from app.routes import settings as settings_routes
from app.routes import monitoring

logger = get_logger(__name__)
app_settings: Settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Lifespan context manager for startup and shutdown."""
    setup_logging()
    logger.info(f"Starting {app_settings.app_name} v{app_settings.app_version}")
    await init_db()
    logger.info("Database initialized")
    yield
    logger.info("Shutting down")
    await close_db()


def create_app() -> FastAPI:
    """Create and configure FastAPI application.

    Returns:
        Configured FastAPI application
    """
    app = FastAPI(
        title=app_settings.app_name,
        version=app_settings.app_version,
        description="Orchestrator backend with FastAPI, SQLAlchemy, and PostgreSQL",
        lifespan=lifespan,
    )

    @app.exception_handler(APIError)
    async def api_error_handler(request: Request, exc: APIError):
        """Handle API errors with v2.0 semantics."""
        return JSONResponse(
            status_code=exc.status_code,
            content={
                "code": exc.code,
                "message": exc.message,
                "details": exc.details,
                "timestamp": datetime.utcnow().isoformat(),
            },
        )

    @app.exception_handler(Exception)
    async def general_exception_handler(request: Request, exc: Exception):
        """Handle unexpected exceptions."""
        logger.error(f"Unhandled exception: {str(exc)}", exc_info=True)
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={
                "code": "INTERNAL_SERVER_ERROR",
                "message": "An unexpected error occurred",
                "details": {"error": str(exc)} if app_settings.debug else {},
                "timestamp": datetime.utcnow().isoformat(),
            },
        )

    @app.middleware("http")
    async def log_request_middleware(request: Request, call_next):
        """Log HTTP requests and responses."""
        path = request.url.path
        method = request.method

        try:
            response = await call_next(request)
            logger.info(f"{method} {path} {response.status_code}")
            return response
        except Exception as exc:
            logger.error(f"{method} {path} failed: {str(exc)}")
            raise

    app.include_router(health.router)
    app.include_router(projects.router)
    app.include_router(agent_runs.router)
    app.include_router(settings_routes.router)
    app.include_router(orchestration.router)
    app.include_router(artifacts.router)
    app.include_router(metrics.router)
    app.include_router(monitoring.router)

    return app


app = create_app()
