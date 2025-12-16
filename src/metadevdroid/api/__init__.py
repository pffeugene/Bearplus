"""FastAPI application module."""

from .main import app
from .api.qa_routes import router as qa_router

__all__ = ["app", "qa_router"]