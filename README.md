# MetaDevDroid - Multi-Agent Development System with QA Capabilities

MetaDevDroid is a sophisticated multi-agent development system that automates the entire software development lifecycle through intelligent agent coordination. The system features a comprehensive QA agent that generates test plans, test code snippets, and bug reports based on engineer-generated artifacts.

## 🚀 Features

### Multi-Agent Architecture
- **Engineer Agent**: Generates source code, API specifications, and documentation
- **QA Agent**: Creates comprehensive test plans, test code, and bug reports  
- **Orchestrator**: Coordinates agent interactions and pipeline execution
- **SharedMemory**: Unified storage across SQLite, ChromaDB, and Redis

### QA Agent Capabilities
- **Test Plan Generation**: Automated creation of unit, integration, and UI test plans
- **Code Generation**: Runnable test snippets for pytest, Selenium, and unittest
- **Bug Detection**: AI-powered analysis to identify potential issues
- **Failure Analysis**: Vector similarity search for pattern matching
- **Coverage Levels**: Basic, Standard, and Comprehensive test coverage

### Storage Systems
- **SQLite**: Test matrix and execution results
- **ChromaDB**: Failure signatures and embeddings for similarity search
- **Redis**: Real-time alerts and notifications queue

## 📁 Project Structure

```
metadevdroid/
├── src/metadevdroid/
│   ├── agents/
│   │   └── qa.py                 # QA Engineer Agent implementation
│   ├── memory/
│   │   ├── sqlite_storage.py     # SQLite test matrix storage
│   │   ├── chroma_storage.py     # ChromaDB embeddings storage
│   │   ├── redis_storage.py      # Redis alerts and notifications
│   │   └── shared_memory.py      # Unified memory system
│   ├── orchestrator/
│   │   ├── orchestrator.py       # Pipeline orchestration
│   │   └── qa_agent_wrapper.py   # QA agent integration wrapper
│   ├── api/
│   │   ├── qa_routes.py          # FastAPI QA endpoints
│   │   └── __init__.py
│   ├── main.py                   # FastAPI application
│   └── __init__.py
├── tests/
│   ├── test_qa_agent.py         # QA agent tests
│   ├── test_orchestrator.py     # Orchestrator tests  
│   ├── test_memory_systems.py   # Storage system tests
│   └── conftest.py              # Pytest configuration
├── docs/
│   └── qa-agent.md              # QA agent documentation
├── pyproject.toml               # Project configuration
└── README.md                    # This file
```

## 🛠 Installation

### Prerequisites
- Python 3.9+
- Redis server
- SQLite3
- Optional: Ollama for AI-powered analysis

### Install Dependencies
```bash
pip install -e ".[dev]"
```

### Set up Redis
```bash
# Install and start Redis
redis-server
```

### Optional: Set up Ollama
```bash
# Install Ollama
curl -fsSL https://ollama.ai/install.sh | sh

# Start Ollama service
ollama serve
```

## 🔧 Configuration

### Environment Variables
```bash
export REDIS_URL="redis://localhost:6379/0"
export CHROMA_PERSIST_DIR="./chroma_db"
export SQLITE_PATH="./metadevdroid.db"
```

### QA Agent Configuration
```python
from src.metadevdroid.agents.qa import QAConfiguration, TestType, CoverageLevel

config = QAConfiguration(
    target_module="src/myapp/core/models.py",
    coverage_level=CoverageLevel.STANDARD,
    test_types=[TestType.UNIT, TestType.INTEGRATION],
    engineer_artifacts={
        "source_code": {"type": "python_code", "content": "..."},
        "api_specs": {"type": "openapi", "content": "..."}
    },
    generate_code_snippets=True,
    produce_bug_reports=True,
    similarity_threshold=0.8
)
```

## 🚀 Usage

### Running the FastAPI Server
```bash
cd src
python -m metadevdroid.main

# Server will be available at http://localhost:8000
# API documentation at http://localhost:8000/docs
```

### Using the QA Agent Programmatically
```python
import asyncio
from src.metadevdroid import QAEngineerAgent, SharedMemory, QAConfiguration

async def main():
    # Initialize shared memory
    shared_memory = SharedMemory()
    
    # Create QA agent
    qa_agent = QAEngineerAgent(shared_memory)
    
    # Configure and execute QA pipeline
    config = QAConfiguration(...)
    results = await qa_agent.execute_qa_pipeline(config)
    
    print(f"Generated {results['execution_summary']['total_test_cases']} test cases")

asyncio.run(main())
```

### API Usage Examples

#### Execute QA Validation
```bash
curl -X POST "http://localhost:8000/api/v1/agents/qa/validate" \
  -H "Content-Type: application/json" \
  -d '{
    "target_module": "src/myapp/models.py",
    "coverage_level": "standard",
    "test_types": ["unit", "integration"],
    "engineer_artifacts": {
      "source_code": {
        "artifact_type": "python_code",
        "content": "def process_user(): pass"
      }
    }
  }'
```

#### Get Test Matrix Summary
```bash
curl "http://localhost:8000/api/v1/agents/qa/test-matrix/summary"
```

#### Find Similar Failures
```bash
curl -X POST "http://localhost:8000/api/v1/agents/qa/failures/similar" \
  -H "Content-Type: application/json" \
  -d '{
    "failure_description": "Module import error",
    "module_path": "src/myapp/models.py"
  }'
```

## 🧪 Testing

### Run All Tests
```bash
pytest
```

### Run Specific Test Categories
```bash
# QA agent tests with mocked Ollama
pytest -m mock_ollama tests/test_qa_agent.py

# Orchestrator integration tests
pytest tests/test_orchestrator.py

# Memory system tests
pytest tests/test_memory_systems.py
```

### Test Coverage
```bash
pytest --cov=src/metadevdroid --cov-report=html
```

## 📊 Features Deep Dive

### Test Plan Generation
The QA agent analyzes engineer artifacts to generate comprehensive test plans:

- **Component Analysis**: Identifies functions, classes, and integration points
- **Coverage Strategy**: Adjusts test depth based on coverage level
- **Test Case Generation**: Creates specific test scenarios for each component
- **Dependency Tracking**: Links test cases to engineer artifacts

### Code Generation
Automated generation of production-ready test code:

- **Unit Tests**: pytest-compatible with mocking and fixtures
- **Integration Tests**: API testing with environment setup
- **UI Tests**: Selenium WebDriver with cross-browser support

### Bug Detection
AI-powered analysis identifies potential issues:

- **Pattern Analysis**: Detects common bug patterns
- **Coverage Gaps**: Identifies untested code paths
- **Failure Similarity**: Uses embeddings to find similar past issues
- **Risk Assessment**: Prioritizes issues by severity and impact

### Memory Systems
Three-tier storage architecture:

- **SQLite**: Relational data for test matrices and execution results
- **ChromaDB**: Vector embeddings for similarity search and pattern matching
- **Redis**: Real-time alerts, notifications, and execution history

## 🔄 Pipeline Integration

### Sequential Execution
```
Planning → Development (Engineer) → Testing (QA) → Deployment → Monitoring
```

### Agent Dependencies
1. **Engineer Agent** produces code artifacts
2. **QA Agent** consumes artifacts to generate tests
3. **Deployment Agent** uses test artifacts for validation
4. **Monitoring Agent** tracks test execution patterns

### Artifact Flow
```
Engineer Output → QA Analysis → Test Plans + Code + Reports
                                    ↓
                              SharedMemory Storage
                                    ↓
                              API Responses + Alerts
```

## 🛡 Error Handling

### Robust Error Recovery
- Graceful degradation when external services are unavailable
- Comprehensive logging with structured output
- Automatic retry mechanisms for transient failures
- Circuit breaker patterns for external dependencies

### Monitoring and Alerting
- Real-time alerts for test failures
- Performance metrics tracking
- Health checks for all storage systems
- Execution status monitoring

## 📈 Performance

### Optimization Features
- **Async Operations**: Non-blocking I/O for scalability
- **Vector Similarity**: Fast failure pattern matching
- **Efficient Indexing**: Optimized storage queries
- **Batch Processing**: Bulk operations for large datasets

### Scalability
- Horizontal scaling through Redis clustering
- Parallel test generation for multiple modules
- Efficient memory usage with data lifecycle management
- Load balancing for high-throughput scenarios

## 🤝 Contributing

### Development Setup
```bash
# Clone and setup development environment
git clone <repository>
cd metadevdroid
pip install -e ".[dev]"

# Install pre-commit hooks
pre-commit install

# Run tests to verify setup
pytest
```

### Code Style
- **Black** for code formatting
- **isort** for import sorting
- **mypy** for type checking
- **flake8** for linting

### Testing Requirements
- All new features must include tests
- Use appropriate test markers (`mock_ollama`, `integration`, etc.)
- Maintain test coverage above 80%
- Mock external dependencies appropriately

## 📝 API Reference

### QA Agent Endpoints

#### POST `/agents/qa/validate`
Execute complete QA pipeline with engineer artifacts.

**Request:**
```json
{
  "target_module": "string",
  "coverage_level": "basic|standard|comprehensive", 
  "test_types": ["unit", "integration", "ui"],
  "engineer_artifacts": {
    "artifact_name": {
      "artifact_type": "string",
      "content": "string",
      "module_path": "string",
      "metadata": {}
    }
  },
  "generate_code_snippets": true,
  "produce_bug_reports": true,
  "similarity_threshold": 0.8
}
```

**Response:**
```json
{
  "test_plan_id": "string",
  "status": "completed",
  "test_cases_count": 10,
  "code_snippets_generated": 8,
  "bug_reports_count": 2,
  "execution_time_ms": 1500,
  "test_plan": {},
  "code_snippets": {},
  "bug_reports": []
}
```

#### GET `/agents/qa/test-matrix/summary`
Retrieve comprehensive test matrix statistics.

#### POST `/agents/qa/failures/similar`
Search for similar test failures using vector embeddings.

#### GET `/agents/qa/alerts`
Retrieve active QA alerts from Redis queue.

## 📚 Documentation

- **[QA Agent Documentation](docs/qa-agent.md)**: Comprehensive guide to QA agent features and usage
- **[API Documentation](http://localhost:8000/docs)**: Interactive API documentation (when server running)
- **[Architecture Overview](docs/architecture.md)**: System architecture and design patterns

## 🐛 Known Issues

### Current Limitations
- Ollama integration requires manual setup for AI analysis
- Large test suites may require increased memory allocation
- ChromaDB performance may degrade with very large embedding sets
- Redis alerts cleanup is manual (automated cleanup available via API)

### Workarounds
- Use fallback analysis when Ollama is unavailable
- Monitor memory usage for large projects
- Implement periodic ChromaDB maintenance
- Schedule automated alert cleanup via cron jobs

## 📄 License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.

## 🙏 Acknowledgments

- Built with FastAPI for high-performance async API
- Powered by vector similarity search through ChromaDB
- Real-time capabilities enabled by Redis
- Test automation inspired by pytest and Selenium best practices

## 📞 Support

For questions, issues, or contributions:

- **Issues**: Create GitHub issues for bugs and feature requests
- **Discussions**: Use GitHub Discussions for questions and ideas
- **Documentation**: Check [docs/](docs/) for detailed guides
- **API**: Explore interactive docs at `/docs` endpoint