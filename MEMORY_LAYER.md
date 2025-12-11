# Memory Layer Documentation

## Overview

The memory layer provides a comprehensive persistence solution with three integrated backends:

1. **SQLite with SQLModel** - Structured entity storage for Projects, Requirements, Tasks, and AgentRuns
2. **ChromaDB** - Vector store for semantic search and embeddings
3. **Redis** - Ephemeral cache for performance optimization

All backends support graceful fallbacks when unavailable, ensuring the system remains operational.

## Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                     SharedMemory Interface                   │
└─────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────┐
│                      MemoryService                           │
│  (Coordinates operations across all backends)                │
└─────────────────────────────────────────────────────────────┘
                              │
         ┌────────────────────┼────────────────────┐
         ▼                    ▼                    ▼
┌──────────────────┐ ┌──────────────────┐ ┌──────────────────┐
│  SQL Repositories │ │   VectorStore    │ │   CacheBackend   │
│   (SQLModel)      │ │   (ChromaDB)     │ │    (Redis)       │
└──────────────────┘ └──────────────────┘ └──────────────────┘
```

## Entities

### Project
- `id`: Primary key
- `name`: Project name (indexed)
- `description`: Optional description
- `created_at`, `updated_at`: Timestamps
- Relationships: `requirements`, `tasks`

### Requirement
- `id`: Primary key
- `project_id`: Foreign key to Project
- `title`: Requirement title
- `description`: Optional description
- `priority`: Integer priority (default: 0)
- `created_at`, `updated_at`: Timestamps
- Relationships: `project`, `tasks`

### Task
- `id`: Primary key
- `project_id`: Foreign key to Project
- `requirement_id`: Optional foreign key to Requirement
- `title`: Task title
- `description`: Optional description
- `status`: TaskStatus enum (PENDING, IN_PROGRESS, COMPLETED, FAILED)
- `created_at`, `updated_at`, `completed_at`: Timestamps
- Relationships: `project`, `requirement`, `agent_runs`

### AgentRun
- `id`: Primary key
- `task_id`: Foreign key to Task
- `agent_name`: Name of the agent
- `status`: AgentRunStatus enum (STARTED, RUNNING, COMPLETED, FAILED)
- `input_data`, `output_data`, `error_message`: Optional data fields
- `started_at`, `completed_at`: Timestamps
- Relationships: `task`

### Embedding
- `id`: Primary key
- `entity_type`: Type of entity (e.g., "project", "task")
- `entity_id`: ID of the entity
- `text_content`: Text that was embedded
- `vector_id`: Optional ChromaDB vector ID
- `created_at`: Timestamp

## Configuration

Configuration is managed via environment variables or `.env` file:

```bash
# Database Configuration
DATABASE_URL=sqlite:///./metadevdroid.db

# Redis Configuration
REDIS_ENABLED=false
REDIS_URL=redis://localhost:6379/0

# ChromaDB Configuration
CHROMA_ENABLED=false
CHROMA_PERSIST_DIRECTORY=./chroma_data
CHROMA_COLLECTION_NAME=metadevdroid_embeddings

# Embedding Configuration
EMBEDDING_MODEL=llama3
EMBEDDING_PROVIDER=ollama

# Cache Configuration
CACHE_TTL=3600
```

## Usage

### Initialization

```python
from metadevdroid.memory import create_memory_service
from metadevdroid.memory.database import create_db_and_tables

# Initialize database schema
create_db_and_tables()

# Create memory service instance
memory = create_memory_service()
```

### Basic Operations

#### Creating Entities

```python
# Create a project
project = memory.create_project(
    name="My Project",
    description="A sample project"
)

# Create a requirement
requirement = memory.create_requirement(
    project_id=project.id,
    title="Core Feature",
    description="Implement core functionality",
    priority=1
)

# Create a task
task = memory.create_task(
    project_id=project.id,
    requirement_id=requirement.id,
    title="Design Schema",
    description="Design database schema"
)

# Create an agent run
agent_run = memory.create_agent_run(
    task_id=task.id,
    agent_name="DesignAgent",
    input_data="Design user management schema"
)
```

#### Reading Entities

```python
# Get a project
project = memory.get_project(project_id=1)

# List all projects
projects = memory.list_projects()

# List requirements for a project
requirements = memory.list_requirements(project_id=1)

# List tasks for a project
tasks = memory.list_tasks(project_id=1)
```

#### Updating Entities

```python
# Update a project
memory.update_project(
    project_id=1,
    name="Updated Project Name",
    description="Updated description"
)

# Update a task status
memory.update_task(
    task_id=1,
    status=TaskStatus.COMPLETED
)

# Update an agent run
memory.update_agent_run(
    run_id=1,
    status=AgentRunStatus.COMPLETED,
    output_data="Schema design completed"
)
```

#### Deleting Entities

```python
# Delete a project
success = memory.delete_project(project_id=1)
```

### Vector Search

When ChromaDB is enabled, entities are automatically indexed for semantic search:

```python
# Search for similar entities
results = memory.search_similar(
    query="user authentication",
    entity_type="task",
    limit=5
)

for result in results:
    print(f"Entity: {result['id']}, Distance: {result['distance']}")
```

### Caching

When Redis is enabled, frequently accessed data is automatically cached:

```python
# Manual cache operations
memory.set_cached("my_key", {"data": "value"}, ttl=600)
value = memory.get_cached("my_key")
memory.invalidate_cache("my_key")
```

## Database Management

### Initialize Database

```bash
poetry run python -m metadevdroid.scripts.init_db
```

This command:
1. Creates all database tables
2. Seeds the database with sample data (if possible)
3. Reports configuration status (Redis, ChromaDB)

### Manual Migration

The system uses SQLModel's metadata-based table creation. For more complex migrations, Alembic can be integrated:

```bash
# Initialize Alembic (optional)
alembic init alembic

# Create migration
alembic revision --autogenerate -m "description"

# Apply migration
alembic upgrade head
```

## Testing

The test suite includes:
- Unit tests for repositories (CRUD operations)
- Integration tests for MemoryService
- Mock tests for ChromaDB and Redis (ensuring graceful fallbacks)
- Tests for cache invalidation paths
- Tests for vector upsert and query operations

Run tests:

```bash
poetry run pytest -v
```

Run with coverage:

```bash
poetry run pytest --cov=metadevdroid --cov-report=html
```

## Graceful Fallbacks

The system is designed to operate even when some backends are unavailable:

1. **ChromaDB unavailable**: Vector search returns empty results, but all other operations continue normally
2. **Redis unavailable**: Cache operations fail silently, data is fetched directly from the database
3. **Database connection issues**: Will raise exceptions as this is the primary data store

## Performance Considerations

1. **Caching Strategy**: Frequently accessed entities are cached with configurable TTL
2. **Cache Invalidation**: Automatic cache invalidation on updates/deletes with pattern-based clearing
3. **Vector Search**: Only indexes entities when ChromaDB is available and enabled
4. **Database Connection Pooling**: SQLAlchemy connection pooling for concurrent access

## Integration Example

```python
from metadevdroid.memory import create_memory_service
from metadevdroid.memory.database import create_db_and_tables

class Orchestrator:
    def __init__(self):
        create_db_and_tables()
        self.memory = create_memory_service()
    
    def process_task(self, task_id: int):
        task = self.memory.get_task(task_id)
        
        # Create agent run
        run = self.memory.create_agent_run(
            task_id=task_id,
            agent_name="ProcessingAgent"
        )
        
        # Process...
        
        # Update status
        self.memory.update_agent_run(
            run.id,
            status=AgentRunStatus.COMPLETED,
            output_data="Task processed successfully"
        )
        
        self.memory.update_task(
            task_id,
            status=TaskStatus.COMPLETED
        )

orchestrator = Orchestrator()
orchestrator.process_task(1)
```

## API Reference

See `metadevdroid.memory.interface.SharedMemory` for the complete interface specification.

## Future Enhancements

Potential areas for extension:
1. Support for PostgreSQL/MySQL as SQL backend
2. Integration with additional vector stores (Pinecone, Weaviate)
3. Distributed caching with Redis Cluster
4. Event sourcing for audit trails
5. Soft deletes with trash/restore functionality
6. Full-text search integration
