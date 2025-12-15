# Orchestrator Backend

A modular backend application built with FastAPI, SQLAlchemy, and PostgreSQL. The system orchestrates execution of 10 agent modules, manages projects, and provides REST APIs for project management, settings configuration, and artifact handling.

## Architecture

### Core Components

- **FastAPI REST API**: HTTP layer for all operations
- **SQLAlchemy ORM**: Database abstraction with async support
- **PostgreSQL**: Persistent data storage
- **Orchestrator**: Coordinates execution of agent workflows
- **Agent Modules**: 10 pluggable agents for data processing
- **Shared Memory**: Inter-agent communication store

### Project Structure

```
app/
├── agents/                 # 10 agent implementations
│   ├── base.py            # Base agent interface
│   ├── agent_1.py         # Data Ingestion
│   ├── agent_2.py         # Data Validation
│   └── ...                # Additional agents
├── orchestrator/          # Orchestration logic
│   └── orchestrator.py    # Agent execution coordination
├── shared_memory/         # Inter-agent communication
│   └── memory.py          # Shared memory store
├── routes/                # API endpoints
│   ├── health.py          # Health checks
│   ├── projects.py        # Project management
│   ├── agent_runs.py      # Agent execution tracking
│   ├── settings.py        # System settings
│   ├── orchestration.py   # Launch and batch operations
│   ├── artifacts.py       # Artifact management
│   └── metrics.py         # Prometheus metrics
├── repositories/          # Data access layer
│   ├── base.py            # Base repository
│   ├── project.py         # Project repository
│   ├── agent_run.py       # Agent run repository
│   ├── artifact.py        # Artifact repository
│   └── system_setting.py  # Settings repository
├── models.py              # SQLAlchemy models
├── schemas.py             # Pydantic schemas
├── database.py            # Database setup
├── config.py              # Configuration
├── logging.py             # JSON logging
├── errors.py              # Error handling (v2.0 semantics)
├── security.py            # Authentication and authorization
├── metrics.py             # Prometheus metrics
└── main.py                # Application factory
```

## Installation

### Prerequisites

- Python 3.11+
- PostgreSQL 12+
- Poetry or pip

### Setup

1. Clone the repository:

```bash
git clone <repository-url>
cd orchestrator-backend
```

2. Install dependencies:

```bash
poetry install
```

3. Configure environment:

```bash
cp .env.example .env
```

4. Update `.env` with your database credentials:

```env
DATABASE_URL="postgresql://user:password@localhost:5432/orchestrator"
ADMIN_API_KEY="your-admin-key"
```

## Running the Application

### Development Server

```bash
poetry run python main.py
```

The server will start on `http://localhost:8000` by default.

### Production

```bash
poetry run uvicorn app.main:app --host 0.0.0.0 --port 8000
```

## API Endpoints

### Health & Monitoring

- `GET /health` - Health check
- `GET /ready` - Readiness check
- `GET /metrics` - Prometheus metrics

### Project Management

- `POST /projects` - Create project
- `GET /projects` - List projects
- `GET /projects/{id}` - Get project details
- `PUT /projects/{id}` - Update project
- `DELETE /projects/{id}` - Delete project
- `GET /projects/{id}/history` - Get project execution history

### Agent Runs

- `GET /agent-runs` - List agent runs
- `GET /agent-runs/{id}` - Get agent run details

### Settings Management (Admin)

- `POST /settings` - Create setting
- `GET /settings` - List settings
- `GET /settings/{id}` - Get setting
- `PUT /settings/{id}` - Update setting
- `DELETE /settings/{id}` - Delete setting

### Orchestration

- `POST /orchestration/projects/{id}/launch` - Launch project
- `POST /orchestration/projects/batch-launch` - Launch multiple projects
- `GET /orchestration/agents` - Get available agents

### Artifacts

- `POST /artifacts` - Create artifact
- `GET /artifacts` - List artifacts
- `GET /artifacts/{id}` - Get artifact
- `DELETE /artifacts/{id}` - Delete artifact

## Authentication

All API endpoints require authentication via API key:

```bash
curl -H "Authorization: Bearer YOUR_API_KEY" http://localhost:8000/projects
```

Use `ADMIN_API_KEY` from environment for admin endpoints.

## Domain Models

### Project

- `id` (int): Primary key
- `name` (str): Project name
- `description` (str, optional): Description
- `status` (str): Status (draft, running, completed, failed)
- `created_at` (datetime): Creation timestamp
- `updated_at` (datetime): Last update timestamp
- `created_by` (str, optional): Creator identifier

### AgentRun

- `id` (int): Primary key
- `project_id` (int): Foreign key to Project
- `agent_type` (str): Type of agent (agent_1 to agent_10)
- `status` (str): Status (pending, running, completed, failed)
- `result` (dict, optional): Execution result
- `error` (str, optional): Error message if failed
- `started_at` (datetime, optional): Start time
- `completed_at` (datetime, optional): Completion time
- `duration_ms` (int, optional): Execution duration
- `created_at` (datetime): Creation timestamp

### Artifact

- `id` (int): Primary key
- `project_id` (int): Foreign key to Project
- `name` (str): Artifact name
- `artifact_type` (str): Type of artifact
- `content_path` (str): Path to stored content
- `size_bytes` (int): Size in bytes
- `checksum` (str, optional): Content checksum
- `created_at` (datetime): Creation timestamp

### SystemSetting

- `id` (int): Primary key
- `key` (str): Unique setting key
- `value` (str): JSON encoded value
- `description` (str, optional): Setting description
- `category` (str): Category (llm, agent, general, etc.)
- `is_secret` (bool): Whether value is secret
- `created_at` (datetime): Creation timestamp
- `updated_at` (datetime): Last update timestamp

## Error Handling

The API uses v2.0 error semantics with structured error responses:

```json
{
  "code": "RESOURCE_NOT_FOUND",
  "message": "Project with id 123 not found",
  "details": {
    "resource": "Project",
    "resource_id": 123
  },
  "timestamp": "2024-01-01T00:00:00"
}
```

## Logging

Structured JSON logging is enabled by default. Configure with environment variables:

- `LOG_LEVEL`: Logging level (INFO, DEBUG, WARNING, ERROR)
- `LOG_FORMAT`: Format (json, standard)

## Testing

Run tests with pytest:

```bash
poetry run pytest
```

Run with coverage:

```bash
poetry run pytest --cov=app
```

## Agent Stubs

All 10 agents implement a common interface:

1. **Agent 1**: Data Ingestion
2. **Agent 2**: Data Validation
3. **Agent 3**: Data Transformation
4. **Agent 4**: Feature Engineering
5. **Agent 5**: Model Training
6. **Agent 6**: Model Evaluation
7. **Agent 7**: Model Deployment
8. **Agent 8**: Monitoring
9. **Agent 9**: Reporting
10. **Agent 10**: Cleanup

Each agent:
- Inherits from `BaseAgent`
- Implements `async execute(context: dict) -> dict`
- Can be invoked individually or as part of a workflow
- Returns structured results

## Configuration

All configuration is managed through environment variables. See `.env.example` for all available options.

## WebSocket Support

The API is designed to be compatible with future WebSocket notifications. Agent runs and project events can be streamed in real-time using WebSocket connections.

## Development

### Code Style

- Black for formatting
- Ruff for linting
- MyPy for type checking

Format code:

```bash
poetry run black app tests
```

Lint:

```bash
poetry run ruff check app tests
```

Type check:

```bash
poetry run mypy app
```

### Database Migrations

Uses Alembic for migrations:

```bash
poetry run alembic init migrations
poetry run alembic revision --autogenerate -m "Initial migration"
poetry run alembic upgrade head
```

## License

MIT
