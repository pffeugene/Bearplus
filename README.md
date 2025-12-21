# MetaDevDroid

AI-powered development assistant using FastAPI, LangChain, and LangGraph.

## Architecture Overview

MetaDevDroid is built with a modular architecture designed for scalability and maintainability:

```
src/metadevdroid/
├── core/          # Core utilities and shared functionality
├── memory/        # State management and persistence layers
├── api/           # FastAPI application, routes, and HTTP handlers
├── agents/        # LangChain/LangGraph agent implementations
└── ui/            # User interface components (web, CLI, etc.)
```

### Key Components

- **FastAPI**: High-performance web framework for building APIs
- **LangChain/LangGraph**: Framework for building AI agent chains
- **Ollama**: Local LLM integration
- **ChromaDB**: Vector database for semantic search and memory
- **SQLModel/SQLAlchemy**: ORM for database operations
- **Redis**: Caching and session management
- **Pydantic**: Data validation and settings management
- **structlog**: Structured logging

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
- **`api/`**: FastAPI application, routes, and middleware
- **`agents/`**: AI agent implementations using LangChain/LangGraph
- **`ui/`**: User interface components (web, CLI)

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
