"""FastAPI application for MetaDevDroid."""

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from ..memory.shared_memory import SharedMemory
from ..orchestrator.pipeline import OrchestratorPipeline
from .routes import router

logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Lifespan context manager for startup/shutdown events."""
    logger.info("Starting MetaDevDroid API")
    app.state.memory = SharedMemory()
    app.state.orchestrator = OrchestratorPipeline(app.state.memory)
    app.state.orchestrator.register_product_owner_stage()
    logger.info("MetaDevDroid API ready")
    yield
    logger.info("Shutting down MetaDevDroid API")


app = FastAPI(
    title="MetaDevDroid API",
    description="AI-powered software development orchestration platform",
    version="0.1.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(router, prefix="/api/v1")


@app.get("/")
async def root():
    """Root endpoint."""
    return {
        "name": "MetaDevDroid API",
        "version": "0.1.0",
        "status": "running",
        "docs": "/docs",
    }


@app.get("/health")
async def health():
    """Health check endpoint."""
    return {"status": "healthy"}
