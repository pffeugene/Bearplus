# MetaDevDroid

A meta development droid with a comprehensive memory layer supporting:
- **SQLite (SQLModel)** for structured entities (Projects, Requirements, Tasks, AgentRun)
- **ChromaDB** for vector embeddings and semantic search
- **Redis** for ephemeral caching and performance optimization

## Features

- 🗄️ Structured entity storage with SQLModel
- 🔍 Vector similarity search with ChromaDB
- ⚡ Fast caching with Redis
- 🔄 Automatic synchronization between SQL, vectors, and cache
- 🛡️ Graceful fallbacks when services are unavailable
- ⚙️ Flexible configuration via environment variables
- 🧪 Comprehensive test coverage with mocked backends

## Setup

```bash
# Install dependencies
poetry install

# Initialize database schema
poetry run python -m metadevdroid.scripts.init_db
```

## Configuration

Copy `.env.example` to `.env` and configure:

```bash
# Enable/disable backends
REDIS_ENABLED=false
CHROMA_ENABLED=false

# Set connection strings
DATABASE_URL=sqlite:///./metadevdroid.db
REDIS_URL=redis://localhost:6379/0

# Configure embeddings
EMBEDDING_MODEL=llama3
EMBEDDING_PROVIDER=ollama
```

## Usage

```python
from metadevdroid.memory import create_memory_service

# Create memory service (automatically configured from environment)
memory = create_memory_service()

# Create entities
project = memory.create_project(name="My Project")
task = memory.create_task(project_id=project.id, title="Implement feature")

# Query with automatic caching
project = memory.get_project(project_id=1)

# Vector similarity search (when ChromaDB enabled)
results = memory.search_similar("user authentication", entity_type="task")
```

See [MEMORY_LAYER.md](./MEMORY_LAYER.md) for detailed documentation.

## Testing

```bash
# Run all tests
poetry run pytest -v

# Run with coverage
poetry run pytest --cov=metadevdroid --cov-report=html
```

## Examples

See `examples/orchestrator_example.py` for a complete integration example.

## Architecture

The memory layer implements the `SharedMemory` interface with:
- Repository pattern for data access
- Service layer coordinating SQL, vector, and cache operations
- Factory pattern for dependency injection
- Automatic cache invalidation on updates

## License

MIT
