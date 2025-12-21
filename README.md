# MetaDevDroid

AI-powered development assistant using FastAPI, LangChain, and LangGraph.

## Architecture Overview

MetaDevDroid is built with a modular architecture designed for scalability and maintainability:

```
src/metadevdroid/
├── core/          # Core utilities and shared functionality
├── memory/        # State management and persistence layers
├── orchestrator/  # Workflow orchestration with circuit breaker and retry policies
├── api/           # FastAPI application, routes, and HTTP handlers
├── agents/        # LangChain/LangGraph agent implementations
└── ui/            # User interface components (web, CLI, etc.)
```

### Key Components

- **FastAPI**: High-performance web framework for building APIs
- **LangChain/LangGraph**: Framework for building AI agent chains
- **Orchestrator Pipeline**: Workflow orchestration with circuit breaker and retry policies
- **Ollama**: Local LLM integration
- **ChromaDB**: Vector database for semantic search and memory
- **SQLModel/SQLAlchemy**: ORM for database operations
- **Redis**: Caching and session management
- **Pydantic**: Data validation and settings management
- **structlog**: Structured logging

### Workflow Orchestration

MetaDevDroid includes a robust orchestrator pipeline for managing complex AI workflows with:

#### Circuit Breaker Pattern
- **Consecutive Failure Detection**: Automatically opens circuit after N failures within a time window
- **Recovery Testing**: Transitions to HALF_OPEN state to test service recovery
- **Failure Threshold Configuration**: Configurable failure thresholds and recovery timeouts
- **State Management**: CLOSED, OPEN, and HALF_OPEN states with automatic transitions

#### Retry Policies with Exponential Backoff
- **Configurable Retry Limits**: Per-stage retry attempt limits to prevent infinite loops
- **Exponential Backoff**: Progressive delay increases between retry attempts
- **Jitter**: Random jitter to prevent thundering herd problems
- **Timeout Support**: Stage-level timeout enforcement with graceful handling

#### Workflow Graph Management
- **Stage Dependencies**: Define execution order and dependencies between workflow stages
- **Conditional Execution**: Optional conditions to determine when stages should run
- **Parallel Execution**: Support for running independent stages concurrently
- **State Tracking**: Real-time tracking of stage execution states and results

#### Error Handling and Telemetry
- **Structured Error Context**: Comprehensive error information including stack traces and metadata
- **Telemetry Emission**: Automatic telemetry collection for monitoring and debugging
- **Run Status Updates**: Real-time status updates through shared memory interface
- **Graceful Degradation**: API remains responsive even when downstream agents fail

#### Advanced Features
- **Infinite Loop Prevention**: Track stage visit history to prevent endless retry loops
- **Metrics Collection**: Execution time, success rates, and retry statistics
- **Parallel Stage Execution**: Configure maximum parallel stages for performance
- **Timeout Enforcement**: Overall pipeline timeouts to prevent hanging workflows

## Getting Started

### Prerequisites

- Python 3.10 or higher
- [Poetry](https://python-poetry.org/) for dependency management
- [Docker](https://www.docker.com/) (optional, for services)

### Installation

1. **Clone the repository** (if not already done):
   ```bash
   git clone <repository-url>
   cd metadevdroid
   ```

2. **Install dependencies**:
   ```bash
   make install
   # or
   poetry install
   ```

3. **Set up environment variables**:
   ```bash
   cp .env.example .env
   # Edit .env with your local configuration
   ```

4. **Initialize the database** (when ready):
   ```bash
   poetry run alembic upgrade head
   ```

### Running the Application

```bash
# Using Makefile
make run

# Or directly with Poetry
poetry run uvicorn metadevdroid.api.app:create_app --factory --reload
```

The API will be available at `http://localhost:8000`

API documentation:
- Swagger UI: `http://localhost:8000/docs`
- ReDoc: `http://localhost:8000/redoc`

## Development

### Running Tests

```bash
# Run all tests
make test

# Run tests with coverage report
make test-cov
```

### Code Quality

```bash
# Run linting
make lint

# Format code
make format

# Type checking
make type-check

# Run all checks
make pre-commit
```

### Project Structure

#### `src/metadevdroid/`

- **`config.py`**: Centralized configuration using Pydantic BaseSettings
- **`core/`**: Core utilities (logging, exceptions, helpers)
- **`memory/`**: Memory and state management (RAG, vector stores, session cache)
- **`orchestrator/`**: Workflow orchestration (circuit breaker, retry policies, error handling)
- **`api/`**: FastAPI application, routes, and middleware
- **`agents/`**: AI agent implementations using LangChain/LangGraph
- **`ui/`**: User interface components (web, CLI)

### Using the Orchestrator Pipeline

```python
from metadevdroid.orchestrator import (
    OrchestratorPipeline, 
    PipelineConfig, 
    RetryConfig
)

# Configure pipeline with custom retry policies and circuit breaker
config = PipelineConfig(
    max_parallel_stages=5,
    circuit_breaker_config={
        "failure_threshold": 3,
        "recovery_timeout": 60
    },
    enable_metrics=True,
    timeout=300  # 5 minute timeout
)

pipeline = OrchestratorPipeline("my-ai-workflow", config)

# Define stages with different retry configurations
async def data_preparation_stage(context):
    """Stage that can retry on transient failures."""
    # Data processing logic
    return {"prepared_data": "processed"}

async def ai_analysis_stage(context):
    """Stage that should fail fast on errors."""
    # AI model interaction
    return {"analysis_result": "insights"}

async def report_generation_stage(context):
    """Stage that depends on successful analysis."""
    # Report generation
    return {"report": "final_output"}

# Add stages with dependencies and custom retry policies
await pipeline.add_stage(
    "data_prep", 
    "Data Preparation", 
    data_preparation_stage,
    retry_config=RetryConfig(max_attempts=5, backoff_base=1.0)
)

await pipeline.add_stage(
    "ai_analysis", 
    "AI Analysis", 
    ai_analysis_stage,
    dependencies=["data_prep"],
    retry_config=RetryConfig(max_attempts=2, timeout=30.0)
)

await pipeline.add_stage(
    "report_gen", 
    "Report Generation", 
    report_generation_stage,
    dependencies=["ai_analysis"],
    retry_config=RetryConfig(max_attempts=3, backoff_base=2.0)
)

# Execute the workflow
result = await pipeline.execute({
    "input_data": "your data here",
    "user_preferences": "settings"
})

print(f"Pipeline status: {result['status']}")
print(f"Completed stages: {result['completed_stages']}/{result['total_stages']}")

# Check individual stage results
for stage_result in result['stage_results']:
    print(f"Stage {stage_result['stage_id']}: {stage_result['status']}")
    if stage_result['status'] == 'error':
        print(f"  Error: {stage_result['error']}")

# Get pipeline metrics
if 'metrics' in result:
    for stage_id, metrics in result['metrics'].items():
        print(f"{stage_id} success rate: {metrics['success_rate']:.1f}%")
        print(f"{stage_id} avg execution time: {metrics['average_execution_time']:.2f}s")

# Check circuit breaker status
if 'circuit_breaker' in result:
    cb_status = result['circuit_breaker']
    print(f"Circuit breaker state: {cb_status['state']}")
    if cb_status['recent_failures'] > 0:
        print(f"Recent failures: {cb_status['recent_failures']}")
```

### Configuration Options

#### Pipeline Configuration
- `max_parallel_stages`: Maximum stages to run concurrently (default: 5)
- `default_retry_config`: Default retry policy for all stages
- `circuit_breaker_config`: Circuit breaker configuration dictionary
- `enable_circuit_breaker`: Whether to enable circuit breaker protection
- `enable_metrics`: Whether to collect execution metrics
- `timeout`: Overall pipeline timeout in seconds

#### Retry Configuration
- `max_attempts`: Maximum retry attempts (default: 3)
- `backoff_base`: Base delay for exponential backoff (default: 1.0s)
- `backoff_factor`: Multiplication factor for each retry (default: 2.0)
- `backoff_jitter`: Random jitter percentage (default: 0.1 = 10%)
- `timeout`: Stage execution timeout in seconds
- `retry_on_exceptions`: Tuple of exception types to retry on

#### Circuit Breaker Configuration
- `failure_threshold`: Number of failures to trigger OPEN state (default: 5)
- `recovery_timeout`: Time in seconds before attempting recovery (default: 60)
- `success_threshold`: Successful calls needed in HALF_OPEN to close (default: 3)
- `sliding_window`: Time window for tracking failures (default: 300s)

#### `config/`

Environment-specific configuration files:
- `local.yaml`: Local development settings
- `dev.yaml`: Development environment settings
- `test.yaml`: Test environment settings
- `production.yaml`: Production environment settings

#### `tests/`

Test suite with pytest, organized by module:
- `test_api/`: API endpoint tests
- `test_agents/`: Agent tests
- `test_core/`: Core functionality tests

### Configuration

Configuration is managed through:

1. **Environment Variables** (`.env` file)
   - Copy `.env.example` to `.env`
   - Settings are loaded via `pydantic_settings.BaseSettings`

2. **YAML Config Files** (`config/` directory)
   - Environment-specific configs for local, dev, test, and production
   - Can be used in addition to or instead of environment variables

3. **Programmatic Access**
   ```python
   from metadevdroid.config import get_settings

   settings = get_settings()
   print(settings.app_name)
   print(settings.database_url)
   ```

### Environment Variables

See `.env.example` for all available configuration options:

- `ENVIRONMENT`: Environment mode (local, dev, test, production)
- `DEBUG`: Enable debug mode
- `LOG_LEVEL`: Logging level (DEBUG, INFO, WARNING, ERROR, CRITICAL)
- `DATABASE_URL`: SQLAlchemy database URL
- `REDIS_URL`: Redis connection URL
- `OLLAMA_BASE_URL`: Ollama server URL
- `OLLAMA_MODEL`: Default Ollama model

## Services

### Running Dependencies Locally

Using Docker Compose:

```bash
# Start all services
docker-compose up -d

# Stop all services
docker-compose down
```

Services:
- **PostgreSQL**: Database (port 5432)
- **Redis**: Cache/Sessions (port 6379)
- **Ollama**: Local LLM (port 11434)

## Contributing

1. Create a feature branch from `main`
2. Make your changes
3. Run tests and linting: `make test && make lint`
4. Commit with clear messages
5. Push and create a Pull Request

### Code Style

- **Formatter**: Black (line length: 100)
- **Linter**: Ruff
- **Type Checker**: mypy
- **Python Version**: 3.10+

Pre-commit hooks are available to ensure code quality:

```bash
pre-commit install
```

## Troubleshooting

### Poetry Lock Issues

If you encounter lock file issues:

```bash
poetry lock --no-update
poetry install
```

### Import Errors

Ensure the project is properly installed:

```bash
poetry install
# Verify package can be imported
poetry run python -c "import metadevdroid; print(metadevdroid.__version__)"
```

### Database Issues

For SQLite (local development):
- Database file will be created at `./metadevdroid.db`

For PostgreSQL (dev/production):
- Ensure PostgreSQL is running
- Check `DATABASE_URL` in `.env`

## License

[Add your license information here]

## Support

For issues and questions, please open an issue on the repository.

---

**Happy coding!** 🚀
