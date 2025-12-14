"""Metrics endpoint."""
from fastapi import APIRouter
from prometheus_client import generate_latest

router = APIRouter(tags=["metrics"])


@router.get("/metrics")
async def metrics():
    """Prometheus metrics endpoint.

    Returns:
        Prometheus metrics
    """
    return generate_latest()
