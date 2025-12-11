# MetaDevDroid

AI-powered software development orchestration platform using LangChain/LangGraph agents.

## Architecture

The system is built on a multi-agent architecture where specialized agents handle different stages of software development:

1. **Product Owner Agent** - First stage in the pipeline
   - Gathers market context
   - Generates Product Requirements Document (PRD)
   - Defines target audience and personas
   - Establishes success metrics

2. **SharedMemory** - Persistent storage layer
   - SQLite for structured data
   - ChromaDB for vector embeddings
   - Stores artifacts from all agent stages

3. **Orchestrator Pipeline** - Coordinates agent execution
   - Manages agent workflow
   - Handles data flow between stages
   - Emits telemetry and logging

## Installation

```bash
pip install -e .
```

For development:
```bash
pip install -e ".[dev]"
```

## Configuration

Set up your environment variables:

```bash
export OPENAI_API_KEY="your-api-key"
```

## Usage

### Running the API Server

```bash
uvicorn metadevdroid.api.main:app --reload
```

### API Endpoints

- `POST /api/v1/agents/product-owner/run` - Trigger Product Owner agent
- `GET /api/v1/agents/product-owner/runs/{run_id}` - Get run status and results
- `GET /api/v1/agents/product-owner/artifacts/{run_id}` - Get stored artifacts

### Example Request

```python
import httpx

response = httpx.post(
    "http://localhost:8000/api/v1/agents/product-owner/run",
    json={
        "project_brief": "Build a task management app for remote teams"
    }
)
print(response.json())
```

## Testing

```bash
pytest
```

With coverage:
```bash
pytest --cov=src/metadevdroid --cov-report=html
```

## Agent Pipeline

The Product Owner Agent performs these steps:

1. **Market Context Gathering**
   - Analyzes project brief
   - Performs market research (with optional web search)
   - Identifies competitive landscape

2. **PRD Generation**
   - Defines core requirements
   - Creates user personas
   - Establishes success metrics
   - Documents technical constraints

3. **Data Persistence**
   - Stores structured PRD in SQLite
   - Stores embeddings in ChromaDB for semantic search
   - Makes artifacts available to subsequent pipeline stages

## Development

The project follows these conventions:
- Code formatting: Black (100 char line length)
- Linting: Ruff
- Type hints: Throughout the codebase
- Testing: Pytest with async support
