"""Health check routes."""

from fastapi import APIRouter

from app.config import get_settings
from app.schemas import HealthCheckResponse

router = APIRouter()
settings = get_settings()


@router.get("/health", response_model=HealthCheckResponse)
async def health_check():
    """Health check endpoint.

    Returns:
        Health status
    """
    return HealthCheckResponse(
        status="healthy",
        version=settings.app_version,
        database="connected",
    )


@router.get("/ready")
async def readiness_check():
    """Readiness check endpoint.

    Returns:
        Readiness status
    """
    return {"ready": True}
