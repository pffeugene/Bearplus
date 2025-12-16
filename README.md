# MetaDevDroid - Market Analyst Agent

A comprehensive Market Analyst agent system built with LangChain/LangGraph, FastAPI, and Ollama for intelligent market analysis, competitor research, and niche discovery.

## Features

- **Market Analyst Agent**: Orchestrates market-trend analysis, competitor research, and niche discovery
- **LangGraph Orchestration**: Sequential and parallel execution of agent workflows
- **Shared Memory**: Multi-backend storage (SQLite, Chroma, Redis) for reports, embeddings, and quick lookups
- **FastAPI REST API**: Clean API endpoints with Pydantic validation
- **Comprehensive Testing**: Mocked-LLM unit tests for reliable CI/CD
- **Extensible Architecture**: Easy to add new analysts and workflows

## Installation

```bash
# Install dependencies
pip install -e .

# Install development dependencies
pip install -e ".[dev]"
```

## Quick Start

```bash
# Start the FastAPI server
uvicorn metadevdroid.api.main:app --reload

# Make a market analysis request
curl -X POST "http://localhost:8000/agents/market/analyze" \
  -H "Content-Type: application/json" \
  -d '{
    "target_domain": "AI SaaS",
    "competitors": ["OpenAI", "Anthropic"],
    "analysis_depth": "detailed"
  }'
```

## Configuration

See [docs/MARKET_AGENT.md](docs/MARKET_AGENT.md) for detailed configuration options and extension patterns.

## Testing

```bash
# Run all tests
pytest

# Run with coverage
pytest --cov=src/metadevdroid --cov-report=html
```

## Architecture

- **Agents**: Modular agent implementations extending base agent class
- **Orchestrator**: LangGraph-based workflow orchestration
- **Shared Memory**: Multi-backend storage for agent outputs
- **API**: FastAPI routes with Pydantic models

## License

MIT
