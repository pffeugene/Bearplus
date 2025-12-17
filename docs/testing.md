# Testing Guide

This document provides comprehensive information on how to run tests locally for the Agent Orchestrator project.

## Table of Contents

- [Prerequisites](#prerequisites)
- [Installation](#installation)
- [Running Tests](#running-tests)
- [Test Structure](#test-structure)
- [Coverage Reports](#coverage-reports)
- [Continuous Integration](#continuous-integration)
- [Troubleshooting](#troubleshooting)

## Prerequisites

- Python 3.8 or higher
- pip (Python package installer)
- SQLite (included with Python on most systems)
- PostgreSQL (optional, for integration tests)

## Installation

### 1. Install Dependencies

```bash
# Install the package with test dependencies
pip install -e .[test]

# Or install manually
pip install pytest pytest-asyncio pytest-cov pytest-html pytest-json-report
pip install black isort flake8 mypy
```

### 2. Install Optional Database Support

For PostgreSQL integration tests:
```bash
# Ubuntu/Debian
sudo apt-get install postgresql postgresql-contrib

# macOS
brew install postgresql

# Install Python PostgreSQL driver
pip install asyncpg
```

## Running Tests

### Run All Tests
```bash
pytest
```

### Run Tests by Category

```bash
# Unit tests only (fast)
pytest tests/unit/ -v

# Integration tests only (may be slower)
pytest tests/integration/ -v

# API tests
pytest tests/integration/test_api_contracts.py -v

# WebSocket tests
pytest tests/integration/ -v -m websocket

# SharedMemory tests
pytest tests/ -v -m sharedmemory

# Agent tests
pytest tests/unit/test_agents.py -v

# Workflow tests
pytest tests/integration/test_workflows.py -v
```

### Run Tests with Coverage

```bash
# Generate coverage report
pytest --cov=src/orchestrator --cov-report=html --cov-report=term

# Generate multiple coverage formats
pytest --cov=src/orchestrator --cov-report=xml --cov-report=json --cov-report=html

# Coverage with minimum threshold (fails if below 80%)
pytest --cov=src/orchestrator --cov-fail-under=80
```

### Run Specific Test Files

```bash
# Test specific file
pytest tests/unit/test_core_interfaces.py

# Test specific test class
pytest tests/unit/test_agents.py::TestAnalysisAgent

# Test specific test method
pytest tests/unit/test_agents.py::TestAnalysisAgent::test_analyze_data

# Test with pattern matching
pytest -k "test_execute_task"
```

### Run Tests with Different Configurations

```bash
# Run tests in parallel (requires pytest-xdist)
pytest -n auto

# Run tests sequentially (default)
pytest -n 0

# Run tests with specific markers
pytest -m "unit and not slow"

# Run tests with SQLite only
pytest -m "sqlite"

# Run tests excluding PostgreSQL
pytest -m "not postgres"
```

### Generate Test Reports

```bash
# HTML report
pytest --html=reports/report.html --self-contained-html

# JSON report
pytest --json-report --json-report-file=reports/report.json

# JUnit XML report (for CI/CD)
pytest --junit-xml=reports/junit.xml

# Detailed duration report
pytest --durations=10
```

## Test Structure

```
tests/
├── conftest.py                 # Shared fixtures and configuration
├── unit/                       # Unit tests (fast, isolated)
│   ├── test_core_interfaces.py
│   ├── test_agents.py
│   └── test_sharedmemory.py
├── integration/               # Integration tests (slower, real components)
│   ├── test_workflows.py
│   ├── test_sharedmemory_sqlite.py
│   └── test_api_contracts.py
└── fixtures/                  # Test fixtures and utilities
    └── websocket_events.py
```

### Test Categories

#### Unit Tests
- **Location**: `tests/unit/`
- **Speed**: Fast (< 1 minute)
- **Scope**: Individual components in isolation
- **Dependencies**: Mocks and stubs
- **Examples**: Agent logic, data structures, utility functions

#### Integration Tests  
- **Location**: `tests/integration/`
- **Speed**: Moderate (1-5 minutes)
- **Scope**: Component interactions, real database operations
- **Dependencies**: Real SQLite, FastAPI TestClient
- **Examples**: Multi-agent workflows, API endpoints, database operations

#### API Contract Tests
- **Location**: `tests/integration/test_api_contracts.py`
- **Speed**: Moderate
- **Scope**: REST API endpoints and WebSocket connections
- **Dependencies**: FastAPI TestClient
- **Examples**: HTTP request/response validation, WebSocket events

#### SharedMemory Tests
- **Markers**: `@pytest.mark.sharedmemory`
- **Speed**: Variable
- **Scope**: Persistence layer operations
- **Dependencies**: SQLite/PostgreSQL
- **Examples**: Data storage, retrieval, cleanup

## Coverage Reports

### Generate Coverage Reports

```bash
# Terminal coverage report
pytest --cov=src/orchestrator --cov-report=term-missing

# HTML coverage report (open htmlcov/index.html)
pytest --cov=src/orchestrator --cov-report=html

# XML coverage report (for CI/CD)
pytest --cov=src/orchestrator --cov-report=xml:coverage.xml

# JSON coverage report
pytest --cov=src/orchestrator --cov-report=json:coverage.json
```

### View Coverage Reports

```bash
# View HTML report in browser
open htmlcov/index.html  # macOS
xdg-open htmlcov/index.html  # Linux
start htmlcov/index.html  # Windows
```

### Coverage Thresholds

The project maintains an 80% minimum coverage threshold. To check:

```bash
# Check current coverage meets threshold
pytest --cov=src/orchestrator --cov-fail-under=80

# View coverage breakdown by file
pytest --cov=src/orchestrator --cov-report=term-missing
```

## Continuous Integration

### GitHub Actions

The project uses GitHub Actions for CI/CD with the following workflow:

1. **Lint**: Code formatting, import sorting, linting, type checking
2. **Test**: Unit and integration tests across multiple Python versions
3. **Coverage**: Coverage analysis and reporting
4. **Security**: Security scanning with Bandit and Safety
5. **Build**: Package building and validation

### Local CI Simulation

To simulate CI locally:

```bash
# Run all CI checks locally
./scripts/ci-local.sh

# Or manually:
black --check src/ tests/
isort --check-only src/ tests/
flake8 src/ tests/
mypy src/orchestrator --ignore-missing-imports
pytest tests/ --cov=src/orchestrator --cov-fail-under=80
```

### Required Thresholds

- **Coverage**: ≥ 80%
- **Tests**: All tests must pass
- **Linting**: No violations
- **Type checking**: No errors (warnings allowed)

## Troubleshooting

### Common Issues

#### 1. Import Errors
```bash
# Ensure package is installed in development mode
pip install -e .

# Check PYTHONPATH
export PYTHONPATH="${PYTHONPATH}:$(pwd)"
```

#### 2. Database Connection Errors
```bash
# For SQLite tests, ensure no file permissions issues
chmod 664 *.db  # if database files exist

# For PostgreSQL tests, ensure PostgreSQL is running
brew services start postgresql  # macOS
sudo systemctl start postgresql  # Linux
```

#### 3. WebSocket Test Failures
```bash
# WebSocket tests may fail in certain environments
pytest tests/integration/ -m "not websocket"  # Skip WebSocket tests

# Or increase timeout for WebSocket tests
pytest tests/integration/ -k "websocket" --timeout=30
```

#### 4. Slow Tests
```bash
# Run only fast tests
pytest -m "unit and not slow"

# Run tests in parallel
pip install pytest-xdist
pytest -n auto

# Run specific test file for faster iteration
pytest tests/unit/test_agents.py::TestMockLLMAgent::test_initialize
```

#### 5. Coverage Issues
```bash
# Clear coverage cache
coverage erase
rm -rf .coverage .coverage.*

# Run with verbose coverage
pytest --cov=src/orchestrator --cov-report=term-missing --cov-verbose
```

### Debugging Tests

#### Enable Debug Logging
```bash
# Enable debug logging during tests
pytest --log-cli-level=DEBUG -v

# Log to file
pytest --log-file=test.log --log-cli-level=INFO
```

#### Test Debugging
```bash
# Drop into debugger on test failure
pytest --pdb

# Drop into debugger on first failure
pytest -x --pdb

# Run specific test with debugger
pytest tests/unit/test_agents.py::TestAnalysisAgent::test_analyze_data -s --pdb
```

#### Verbose Output
```bash
# More verbose output
pytest -v -v  # Extra verbose
pytest -vv    # Very verbose
pytest -s     # Don't capture output (print statements visible)
```

### Environment Variables

You can control test behavior with environment variables:

```bash
# Skip slow tests
export PYTEST_SKIP_SLOW=1
pytest -m "not slow"

# Use in-memory SQLite for faster tests
export PYTEST_USE_MEMORY_DB=1

# Enable debug logging
export PYTEST_LOG_LEVEL=DEBUG
```

### Performance Optimization

#### For Development
```bash
# Fast feedback loop
pytest tests/unit/ -x -q

# Run only changed tests (if using Git)
pytest tests/unit/ -k "$(git diff --name-only HEAD~1 -- tests/ | grep test_ | head -10 | sed 's|tests/||' | sed 's|.py||' | sed 's|/|.|g' | sed 's/^/test_/' | head -5 | tr '\n' ' ')"

# Profile test execution
pytest --profile
```

#### For CI/CD
```bash
# Parallel execution for CI
pytest -n auto --dist=worksteal

# Generate all reports for CI
pytest --cov=src/orchestrator --cov-report=xml --cov-report=html --junit-xml=reports/junit.xml --html=reports/report.html --self-contained-html
```

## Test Data Management

### Test Fixtures

The project uses comprehensive fixtures defined in `conftest.py`:

- `mock_agents`: Pre-configured mock agents
- `sqlite_memory_store`: SQLite memory store for testing
- `shared_memory_manager`: SharedMemory manager with stores
- `test_client`: FastAPI test client
- `sample_project_payloads`: Sample data for testing

### Sample Data

Use the project payload fixtures for realistic test data:

```python
def test_with_sample_data(sample_project_payloads):
    analysis_payload = sample_project_payloads["data_analysis"]
    # Use structured test data
```

### Custom Test Data

For custom test data generation:

```python
# Use the fixture generators
def test_dataset_generation(test_dataset_generator):
    data = test_dataset_generator(100)  # Generate 100 records
    assert len(data) == 100
```

## Best Practices

1. **Test Naming**: Use descriptive test names that explain what is being tested
2. **Test Independence**: Each test should be able to run independently
3. **Mock External Dependencies**: Use mocks for external services
4. **Test Coverage**: Aim for high test coverage, especially for critical paths
5. **Performance**: Mark slow tests appropriately and run them separately
6. **Documentation**: Document complex test scenarios
7. **Debugging**: Use appropriate logging and debugging techniques

## Additional Resources

- [Pytest Documentation](https://docs.pytest.org/)
- [Coverage.py Documentation](https://coverage.readthedocs.io/)
- [FastAPI Testing](https://fastapi.tiangolo.com/tutorial/testing/)
- [GitHub Actions Documentation](https://docs.github.com/en/actions)