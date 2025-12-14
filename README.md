# MetaDevDroid Engineer Agent

The MetaDevDroid Engineer Agent is a powerful system for generating, refactoring, and managing Kotlin/Java code modules with advanced orchestration capabilities using LangGraph, persistent memory systems, and comprehensive API endpoints.

## Features

### 🚀 Core Capabilities

- **Code Generation**: Generate Kotlin and Java modules from architect specifications
- **Code Refactoring**: Intelligent refactoring based on natural language instructions
- **Dependency Management**: Automatic Gradle dependency validation and optimization
- **Diff Summarization**: Human-readable summaries of code changes
- **Memory Persistence**: SQLite blueprints and ChromaDB embeddings for code chunks
- **Orchestrated Workflows**: LangGraph-based agent orchestration
- **REST API**: FastAPI endpoints for task submission and monitoring

### 🛠️ Engineer Agent Functions

- Generate/refactor Kotlin/Java modules
- Manage Gradle dependencies with validation
- Summarize code diffs and changes
- Integrate with Architect agent outputs
- Log results to shared memory systems

### 🔧 LangGraph Integration

- Read Architect outputs and emit code patches
- Manage dependency manifests
- Log interactions to SharedMemory
- Orchestrated workflows with error handling

## Architecture

```
┌─────────────────┐    ┌──────────────────┐    ┌─────────────────┐
│   Architect     │───▶│    Engineer      │───▶│   Orchestrator  │
│     Agent       │    │      Agent       │    │    Workflow     │
└─────────────────┘    └──────────────────┘    └─────────────────┘
                                │                        │
                                ▼                        ▼
                       ┌──────────────────┐    ┌─────────────────┐
                       │   Shared Memory  │    │   FastAPI       │
                       │  SQLite + Chroma │    │   Endpoints     │
                       └──────────────────┘    └─────────────────┘
```

## Installation

1. Clone the repository
2. Install dependencies: `pip install -r requirements.txt`
3. Run the application: `python main.py`

## Configuration

### Environment Variables

Configure the Engineer Agent using environment variables:

#### Database Configuration
```bash
export METADEVDROID_DB_PATH="data/metadevdroid.db"
export METADEVDROID_CHROMA_PATH="data/chroma"
```

#### Engineer Agent Settings
```bash
export METADEVDROID_DEFAULT_LANGUAGE="kotlin"  # "kotlin" or "java"
export METADEVDROID_SAFE_MODE="true"           # Enable safety checks
```

#### API Configuration
```bash
export METADEVDROID_API_HOST="0.0.0.0"
export METADEVDROID_API_PORT="8000"
export METADEVDROID_API_RELOAD="true"          # Development mode
```

#### LangGraph Configuration
```bash
export METADEVDROID_LANGGRAPH_DEBUG="false"    # Enable debug mode
```

### Configuration Flags

#### Engineer Agent Configuration

| Flag | Type | Default | Description |
|------|------|---------|-------------|
| `target_module` | string | required | Name of the target module/package |
| `language_focus` | enum | "kotlin" | Programming language focus ("kotlin", "java") |
| `safe_mode` | boolean | true | Enable safety checks and validations |
| `operations` | array | ["generate"] | Operations to perform ["generate", "refactor", "summarize", "analyze"] |

#### Safe Mode Features

When `safe_mode` is enabled, the Engineer Agent provides:

- **Code Validation**: Additional syntax and structure checks
- **Dependency Verification**: Validate dependency versions and compatibility
- **Backup Creation**: Automatic backups before modifications
- **Rollback Support**: Ability to revert changes if needed
- **Safety Comments**: Generated code includes safety documentation

#### Language-Specific Configuration

**Kotlin Configuration:**
```json
{
  "language_focus": "kotlin",
  "kotlin_version": "1.9.0",
  "enable_coroutines": true,
  "compose_support": true
}
```

**Java Configuration:**
```json
{
  "language_focus": "java", 
  "java_version": "17",
  "spring_boot_version": "3.1.0",
  "enable_lombok": false
}
```

## Usage

### FastAPI Endpoints

#### POST /agents/engineer/build

Submit a build task to the Engineer Agent.

**Request Body:**
```json
{
  "architect_output": {
    "module_specification": {
      "package": "com.example.app",
      "class_name": "MainActivity",
      "language": "kotlin"
    },
    "dependencies_needed": [
      {
        "group_id": "androidx.compose",
        "artifact_id": "compose-ui", 
        "version": "1.5.0",
        "scope": "implementation"
      }
    ],
    "code_structure": {
      "MainViewModel": {
        "properties": ["data", "status"],
        "methods": ["loadData", "processData"]
      }
    },
    "design_patterns": ["MVVM"],
    "architecture_decisions": ["Use Compose UI"]
  },
  "target_module": "android_app",
  "language_focus": "kotlin",
  "safe_mode": true,
  "operations": ["generate"],
  "configuration": {
    "include_tests": true,
    "add_documentation": true
  }
}
```

**Response:**
```json
{
  "task_id": "uuid-string",
  "status": "pending",
  "message": "Task submitted successfully"
}
```

#### GET /agents/engineer/build/{task_id}/status

Get the status of a build task.

**Response:**
```json
{
  "task_id": "uuid-string",
  "status": "running",
  "progress": 0.6,
  "message": "Generating code patches",
  "created_at": "2023-12-14T10:30:00Z"
}
```

#### GET /agents/engineer/build/{task_id}

Get the complete result of a build task.

**Response:**
```json
{
  "task_id": "uuid-string",
  "status": "completed",
  "code_patches": [
    {
      "file_path": "MainActivity.kt",
      "patch_type": "addition",
      "language": "kotlin", 
      "confidence": 0.9,
      "content_preview": "// Generated Android Activity"
    }
  ],
  "dependency_manifests": [
    {
      "group_id": "androidx.compose",
      "artifact_id": "compose-ui",
      "version": "1.5.0",
      "scope": "implementation"
    }
  ],
  "diff_summary": "Generated MainActivity.kt with MVVM architecture",
  "execution_time": 2.5
}
```

#### GET /agents/engineer/capabilities

Get capabilities and configuration options.

**Response:**
```json
{
  "supported_languages": ["kotlin", "java"],
  "supported_operations": ["generate", "refactor", "summarize", "analyze"],
  "safe_mode_features": [
    "code_validation",
    "dependency_verification",
    "backup_creation", 
    "rollback_support"
  ],
  "configuration_options": {
    "target_module": "Name of the target module/package",
    "language_focus": "Primary programming language",
    "safe_mode": "Enable safety checks and validations",
    "operations": "List of operations to perform"
  },
  "gradle_features": [
    "dependency_management",
    "build_script_generation",
    "multi_module_support",
    "kotlin_dsl"
  ]
}
```

### Programmatic Usage

```python
from src.metadevdroid.orchestrator import Orchestrator
from src.metadevdroid.models import EngineerRequest, ArchitectOutput, DependencyManifest

# Initialize orchestrator
orchestrator = Orchestrator()

# Create architect output
architect_output = ArchitectOutput(
    module_specification={
        "package": "com.example.app",
        "class_name": "MainActivity",
        "language": "kotlin"
    },
    dependencies_needed=[
        DependencyManifest(
            group_id="androidx.compose",
            artifact_id="compose-ui",
            version="1.5.0"
        )
    ],
    code_structure={
        "MainViewModel": {
            "properties": ["data"],
            "methods": ["loadData"]
        }
    }
)

# Create engineer request
request = EngineerRequest(
    operations=["generate"],
    architect_output=architect_output,
    target_module="android_app",
    language_focus=LanguageType.KOTLIN,
    safe_mode=True
)

# Execute task
response = await orchestrator.submit_engineer_task(request)

if response.status == TaskStatus.COMPLETED:
    print(f"Generated {len(response.code_patches)} code patches")
    print(f"Summary: {response.diff_summary}")
else:
    print(f"Failed: {response.error_message}")
```

## Testing

### Unit Tests

Run unit tests for the Engineer Agent:

```bash
python -m pytest tests/test_engineer_agent.py -v
```

**Test Coverage:**
- Agent initialization and configuration
- Code generation for Kotlin and Java
- Dependency management
- Diff summarization
- Task execution workflows
- Memory system integration

### Integration Tests

Run integration tests for the complete system:

```bash
python -m pytest tests/test_integration.py -v
```

**Integration Test Coverage:**
- Orchestrator workflow management
- FastAPI endpoint validation
- Memory system interactions
- LangGraph workflow orchestration
- Error handling and edge cases

### Mock LLM Testing

The test suite includes comprehensive mocking for LLM calls:

```python
# Example from tests/test_engineer_agent.py
@patch('src.metadevdroid.agents.engineer.EngineerAgent._call_llm')
def test_code_generation_with_mocked_llm(self, mock_llm):
    # Mock LLM response
    mock_llm.return_value = "Generated Kotlin code..."
    
    # Test code generation
    patches = self.engineer.generate_code(...)
    
    # Verify mock was called
    mock_llm.assert_called_once()
    self.assertEqual(len(patches), 1)
```

## Extending the Engineer Agent

### Adding New Code Generators

To add support for new code generators:

1. **Create Generator Class:**
```python
class CustomGenerator:
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.logger = logging.getLogger(__name__)
    
    def generate(self, spec: Dict[str, Any]) -> List[CodePatch]:
        # Implement custom generation logic
        pass
```

2. **Register Generator in Engineer Agent:**
```python
# In EngineerAgent.__init__
self.generators = {
    "kotlin": KotlinGenerator(),
    "java": JavaGenerator(),
    "custom": CustomGenerator(config)
}

# Add to generate_code method
if operation == "custom":
    generator = self.generators["custom"]
    patches = generator.generate(spec)
    all_patches.extend(patches)
```

3. **Add Configuration Support:**
```python
# In config.py
@dataclass
class CustomConfig:
    generator_type: str = "standard"
    custom_options: Dict[str, Any] = field(default_factory=dict)
```

### Adding New Refactoring Patterns

Extend refactoring capabilities:

```python
def _extract_class_example(self, code: str, language: LanguageType) -> str:
    """Extract class from existing code."""
    # Implement class extraction logic
    return refactored_code

def _move_method_example(self, code: str, target_class: str) -> str:
    """Move method to target class."""
    # Implement method movement logic
    return refactored_code

# Add to refactor_code method
elif "extract class" in instructions.lower():
    refactored_content = self._extract_class_example(refactored_content, language)
elif "move method" in instructions.lower():
    refactored_content = self._move_method_example(refactored_content, target_class)
```

### Extending Memory System

Add new storage backends:

```python
class PostgresMemory(SharedMemory):
    """PostgreSQL backend for shared memory."""
    
    def __init__(self, connection_string: str):
        self.conn_str = connection_string
        super().__init__()
    
    def store_blueprint(self, blueprint: CodeBlueprint) -> bool:
        # Implement PostgreSQL storage
        pass
```

### LangGraph Workflow Extensions

Add new workflow steps:

```python
def _validate_dependencies(self, state: EngineerState) -> EngineerState:
    """Validate generated dependencies."""
    # Add dependency validation logic
    return state

def _optimize_code(self, state: EngineerState) -> EngineerState:
    """Apply code optimizations."""
    # Add code optimization logic
    return state

# Add to LangGraphEngineer._build_graph
graph.add_node("validate_dependencies", self._validate_dependencies)
graph.add_node("optimize_code", self._optimize_code)

# Add edges
graph.add_edge("generate_code", "validate_dependencies")
graph.add_edge("validate_dependencies", "optimize_code")
```

## Memory System

### SQLite Blueprints

Code blueprints are stored in SQLite with the following schema:

```sql
CREATE TABLE code_blueprints (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    description TEXT,
    language TEXT NOT NULL,
    build_tool TEXT NOT NULL,
    source_code TEXT NOT NULL,
    dependencies TEXT,
    metadata TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    architect_output_id TEXT
);
```

### ChromaDB Embeddings

Code chunks are embedded and stored in ChromaDB:

- **Collections**: Separate collections for Kotlin and Java
- **Chunking**: Smart code chunking by class/function boundaries
- **Search**: Semantic search for code snippets
- **Metadata**: File paths, language, blueprint references

### Redis Task Queue

Tasks are queued in Redis for async processing:

```python
# Task queue structure
{
    "task_id": "uuid",
    "request": EngineerRequest,
    "status": TaskStatus.PENDING,
    "priority": 5,
    "retry_count": 0
}
```

## API Reference

### EngineerRequest Model

| Field | Type | Description |
|-------|------|-------------|
| `task_id` | string | Unique task identifier |
| `architect_output` | ArchitectOutput | Output from Architect agent |
| `target_module` | string | Target module name |
| `language_focus` | LanguageType | Primary language (Kotlin/Java) |
| `safe_mode` | boolean | Enable safety features |
| `operations` | array | Operations to perform |
| `configuration` | object | Additional configuration |

### ArchitectOutput Model

| Field | Type | Description |
|-------|------|-------------|
| `module_specification` | object | Module details (package, class name, etc.) |
| `design_patterns` | array | Design patterns to apply |
| `architecture_decisions` | array | Architecture decisions |
| `dependencies_needed` | array | Required dependencies |
| `code_structure` | object | Code structure specification |
| `quality_requirements` | object | Quality requirements |

### Response Models

| Model | Fields |
|-------|--------|
| `EngineerBuildResponse` | task_id, status, code_patches, dependency_manifests, diff_summary |
| `BuildTaskStatus` | task_id, status, progress, message, created_at |
| `CodePatchResponse` | file_path, patch_type, language, confidence, content_preview |

## Error Handling

### Error Types

1. **Validation Errors**: Invalid input parameters
2. **Generation Errors**: Code generation failures
3. **Memory Errors**: Storage/retrieval failures
4. **Orchestration Errors**: Workflow execution failures

### Error Response Format

```json
{
  "error": "validation_error",
  "detail": "Invalid language_focus: must be 'kotlin' or 'java'",
  "timestamp": "2023-12-14T10:30:00Z",
  "request_id": "uuid"
}
```

### Retry Logic

- **Max Retries**: 3 attempts for transient failures
- **Backoff Strategy**: Exponential backoff with jitter
- **Circuit Breaker**: Fail fast for persistent failures

## Monitoring and Logging

### Log Levels

- **DEBUG**: Detailed workflow execution
- **INFO**: General operation flow
- **WARNING**: Non-critical issues
- **ERROR**: Failures requiring attention

### Metrics

Key metrics to monitor:

- Task success/failure rates
- Code generation confidence scores
- Memory usage and performance
- API response times
- Error frequency by type

### Health Checks

Monitor system health:

```bash
GET /health
GET /agents/engineer/capabilities
GET /orchestrator/status
```

## Contributing

1. Follow existing code style and patterns
2. Add unit tests for new functionality
3. Update documentation for API changes
4. Ensure integration tests pass
5. Update configuration examples

### Development Setup

```bash
# Install development dependencies
pip install -r requirements.txt
pip install -r requirements-dev.txt

# Run tests
python -m pytest tests/

# Run linting
black src/ tests/
flake8 src/ tests/
mypy src/

# Start development server
python main.py --mode dev
```

## License

This project is part of the MetaDevDroid platform and follows the same licensing terms.