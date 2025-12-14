from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from pydantic import ValidationError
from prometheus_client import make_asgi_app
from opentelemetry import trace
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import ConsoleSpanExporter, BatchSpanProcessor
from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor

from src.api.routes import agents
from src.api.middleware.error_handler import (
    validation_exception_handler,
    generic_exception_handler,
    pydantic_validation_exception_handler
)
from src.utils.logging import setup_logging


setup_logging()


trace.set_tracer_provider(TracerProvider())
trace.get_tracer_provider().add_span_processor(
    BatchSpanProcessor(ConsoleSpanExporter())
)


app = FastAPI(
    title="UI Designer Agent API",
    description="Multi-agent system with UI Designer Agent for automated UI design generation",
    version="1.0.0"
)


app.add_exception_handler(RequestValidationError, validation_exception_handler)
app.add_exception_handler(ValidationError, pydantic_validation_exception_handler)
app.add_exception_handler(Exception, generic_exception_handler)


app.include_router(agents.router)


metrics_app = make_asgi_app()
app.mount("/metrics", metrics_app)


FastAPIInstrumentor.instrument_app(app)


@app.get("/health")
async def health_check():
    return {
        "status": "healthy",
        "service": "ui-designer-agent"
    }


@app.get("/")
async def root():
    return {
        "service": "UI Designer Agent API",
        "version": "1.0.0",
        "endpoints": {
            "run_agent": "POST /agents/ui-designer/run",
            "get_task": "GET /agents/ui-designer/{task_id}",
            "registry": "GET /agents/registry",
            "metrics": "GET /metrics",
            "health": "GET /health"
        }
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
