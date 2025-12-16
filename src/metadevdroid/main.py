"""Main FastAPI application."""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
import uvicorn
import logging
from contextlib import asynccontextmanager

from .api.qa_routes import router as qa_router


# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan events."""
    # Startup
    logger.info("Starting MetaDevDroid application")
    yield
    # Shutdown
    logger.info("Shutting down MetaDevDroid application")


# Create FastAPI application
app = FastAPI(
    title="MetaDevDroid",
    description="Multi-agent development system with QA capabilities",
    version="0.1.0",
    lifespan=lifespan,
)

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Configure appropriately for production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include API routes
app.include_router(qa_router, prefix="/api/v1")


@app.get("/")
async def root():
    """Root endpoint."""
    return {
        "message": "MetaDevDroid API",
        "version": "0.1.0",
        "docs": "/docs",
        "health": "/health"
    }


@app.get("/health")
async def health_check():
    """Health check endpoint."""
    return {
        "status": "healthy",
        "service": "metadevdroid",
        "version": "0.1.0"
    }


if __name__ == "__main__":
    uvicorn.run(
        "src.metadevdroid.main:app",
        host="0.0.0.0",
        port=8000,
        reload=True,
        log_level="info"
    )