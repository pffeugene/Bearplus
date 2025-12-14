# UI Designer Agent

A multi-agent system for automated UI design generation with the UI Designer Agent that produces color palettes, layout specs, and component inventories from project briefs.

## Features

- **UI Designer Agent**: Generates comprehensive UI specifications including colors, layouts, and components
- **REST API**: Full CRUD endpoints for agent management and execution
- **Observability**: Prometheus metrics and OpenTelemetry tracing
- **Graceful Degradation**: Fallback templates when LLM or storage is unavailable
- **Idempotency**: Token-based request deduplication

## Installation

```bash
pip install -r requirements.txt
```

## Running

```bash
python -m src.api.app
```

## API Endpoints

- `POST /agents/ui-designer/run` - Execute UI designer agent
- `GET /agents/ui-designer/{taskId}` - Retrieve task results
- `GET /metrics` - Prometheus metrics endpoint
- `GET /health` - Health check endpoint

## Testing

```bash
pytest tests/ -v --cov=src
```

## Architecture

- **Base Agent Interface**: Abstract base class for all agents
- **Orchestrator**: Pipeline coordination and agent invocation
- **SharedMemory**: Persistent storage for artifacts
- **Metrics**: Prometheus counters and histograms for monitoring
- **Logging**: Structured JSON logging with OpenTelemetry correlation
