"""Main FastAPI application."""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from metadevdroid.api.routes import market

app = FastAPI(
    title="MetaDevDroid Market Analyst API",
    description="API for market analysis using intelligent agents with LangChain/LangGraph",
    version="0.1.0",
    docs_url="/docs",
    redoc_url="/redoc",
)

# Configure CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Configure appropriately for production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include routers
app.include_router(market.router)


@app.get("/")
async def root():
    """Root endpoint with API information."""
    return {
        "name": "MetaDevDroid Market Analyst API",
        "version": "0.1.0",
        "status": "running",
        "endpoints": {
            "docs": "/docs",
            "market_analysis": "/agents/market/analyze",
            "get_analysis": "/agents/market/analyze/{analysis_id}",
            "search_insights": "/agents/market/search",
            "list_analyses": "/agents/market/list",
        }
    }


@app.get("/health")
async def health():
    """Health check endpoint."""
    return {
        "status": "healthy",
        "service": "metadevdroid-api",
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
