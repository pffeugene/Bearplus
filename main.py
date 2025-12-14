"""
Main application entry point for MetaDevDroid.
"""

import uvicorn
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from src.metadevdroid.api import create_app
from src.metadevdroid.config import config


def create_production_app() -> FastAPI:
    """Create production FastAPI application with full configuration."""
    app = create_app()
    
    # Add production-specific middleware and settings
    app.add_middleware(
        CORSMiddleware,
        allow_origins=config.api.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    
    return app


def run_dev_server():
    """Run development server."""
    config.setup_logging("DEBUG")
    app = create_production_app()
    
    uvicorn.run(
        app,
        host=config.api.host,
        port=config.api.port,
        reload=config.api.reload,
        log_level="debug" if config.langgraph.debug_mode else "info"
    )


def run_production_server():
    """Run production server."""
    config.setup_logging("INFO")
    app = create_production_app()
    
    uvicorn.run(
        app,
        host=config.api.host,
        port=config.api.port,
        log_level="info"
    )


if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(description="MetaDevDroid Engineer Agent")
    parser.add_argument(
        "--mode",
        choices=["dev", "prod"],
        default="dev",
        help="Server mode: dev (development) or prod (production)"
    )
    parser.add_argument(
        "--host",
        default=config.api.host,
        help="Host to bind the server to"
    )
    parser.add_argument(
        "--port",
        type=int,
        default=config.api.port,
        help="Port to bind the server to"
    )
    
    args = parser.parse_args()
    
    config.api.host = args.host
    config.api.port = args.port
    
    if args.mode == "dev":
        print("Starting MetaDevDroid in development mode...")
        run_dev_server()
    else:
        print("Starting MetaDevDroid in production mode...")
        run_production_server()