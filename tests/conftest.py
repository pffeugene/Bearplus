"""Test configuration and fixtures for pytest."""

import pytest
import asyncio
import tempfile
import os
from unittest.mock import Mock, AsyncMock, patch
from typing import AsyncGenerator, Generator

from src.metadevdroid.memory.shared_memory import SharedMemory
from src.metadevdroid.agents.qa import QAEngineerAgent, QAConfiguration, TestType, CoverageLevel
from src.metadevdroid.orchestrator.orchestrator import Orchestrator


@pytest.fixture(scope="session")
def event_loop() -> Generator[asyncio.AbstractEventLoop, None, None]:
    """Create event loop for async tests."""
    loop = asyncio.new_event_loop()
    yield loop
    loop.close()


@pytest.fixture
def temp_dir() -> Generator[str, None, None]:
    """Create temporary directory for test files."""
    with tempfile.TemporaryDirectory() as tmpdir:
        yield tmpdir


@pytest.fixture
def temp_db_path(temp_dir) -> Generator[str, None, None]:
    """Create temporary SQLite database path."""
    db_path = os.path.join(temp_dir, "test.db")
    yield db_path


@pytest.fixture
def temp_chroma_dir(temp_dir) -> Generator[str, None, None]:
    """Create temporary ChromaDB directory."""
    chroma_dir = os.path.join(temp_dir, "chroma_db")
    os.makedirs(chroma_dir, exist_ok=True)
    yield chroma_dir


@pytest.fixture
async def mock_shared_memory(temp_db_path, temp_chroma_dir) -> AsyncGenerator[Mock, None]:
    """Create mock shared memory with all storage systems."""
    memory = Mock(spec=SharedMemory)
    
    # Mock SQLite storage
    memory.sqlite = Mock()
    memory.sqlite.create_test_entry = AsyncMock(return_value=True)
    memory.sqlite.update_test_execution = AsyncMock(return_value=True)
    memory.sqlite.update_test_code = Mock(return_value=True)
    memory.sqlite.get_test_by_id = Mock(return_value=None)
    memory.sqlite.get_tests_by_module = Mock(return_value=[])
    memory.sqlite.get_test_matrix_summary = AsyncMock(return_value={})
    
    # Mock ChromaDB storage
    memory.chroma = Mock()
    memory.chroma.add_failure_signature = Mock(return_value=True)
    memory.chroma.search_similar_failures = AsyncMock(return_value=[])
    memory.chroma.add_test_embedding = Mock(return_value=True)
    memory.chroma.find_similar_tests = AsyncMock(return_value=[])
    memory.chroma.get_collection_stats = Mock(return_value={})
    
    # Mock Redis storage
    memory.redis = AsyncMock()
    memory.redis.add_alert = AsyncMock(return_value=True)
    memory.redis.get_active_alerts = AsyncMock(return_value=[])
    memory.redis.acknowledge_alert = AsyncMock(return_value=True)
    memory.redis.get_alert_stats = AsyncMock(return_value={})
    memory.redis.add_test_execution_notification = AsyncMock(return_value=True)
    memory.redis.get_test_execution_history = AsyncMock(return_value=[])
    memory.redis.cleanup_expired_alerts = AsyncMock(return_value=0)
    
    # Mock unified methods
    memory.store_qa_test_plan = AsyncMock(return_value=True)
    memory.update_test_execution_with_failures = AsyncMock(return_value=True)
    memory.find_similar_test_failures = AsyncMock(return_value=[])
    memory.generate_test_matrix_report = AsyncMock(return_value={})
    memory.get_recent_alerts = AsyncMock(return_value=[])
    memory.cleanup_expired_data = AsyncMock(return_value={})
    memory.get_test_entry = Mock(return_value=None)
    memory.get_tests_by_module = Mock(return_value=[])
    memory.update_test_code = Mock(return_value=True)
    
    yield memory


@pytest.fixture
async def mock_ollama_client() -> AsyncGenerator[AsyncMock, None]:
    """Create mock Ollama client for AI operations."""
    client = AsyncMock()
    client.generate = AsyncMock(return_value={
        'response': 'AI analysis response',
        'model': 'mock_model',
        'done': True
    })
    yield client


@pytest.fixture
async def qa_agent(mock_shared_memory, mock_ollama_client) -> AsyncGenerator[QAEngineerAgent, None]:
    """Create QA agent with mocked dependencies."""
    agent = QAEngineerAgent(mock_shared_memory, mock_ollama_client)
    yield agent


@pytest.fixture
async def orchestrator(mock_shared_memory) -> AsyncGenerator[Orchestrator, None]:
    """Create orchestrator with mocked dependencies."""
    orch = Orchestrator(mock_shared_memory)
    yield orch


@pytest.fixture
def sample_engineer_artifacts() -> dict:
    """Create sample engineer artifacts for testing."""
    return {
        "source_code": {
            "type": "python_code",
            "content": """
def calculate_tax(amount, rate=0.1):
    if amount < 0:
        raise ValueError("Amount cannot be negative")
    return amount * rate

class UserManager:
    def __init__(self, database):
        self.db = database
    
    def create_user(self, name, email):
        if not name or not email:
            raise ValueError("Name and email are required")
        return self.db.insert("users", {"name": name, "email": email})
""",
            "module_path": "src/billing/tax_calculator.py"
        },
        "api_specs": {
            "type": "openapi",
            "content": """
openapi: 3.0.0
info:
  title: Tax Calculator API
  version: 1.0.0
paths:
  /calculate:
    post:
      summary: Calculate tax for an amount
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              properties:
                amount:
                  type: number
                rate:
                  type: number
              required: [amount]
""",
            "module_path": "src/api/openapi.yaml"
        },
        "database_model": {
            "type": "sqlalchemy",
            "content": """
from sqlalchemy import Column, Integer, String, DateTime, Boolean
from sqlalchemy.ext.declarative import declarative_base

Base = declarative_base()

class User(Base):
    __tablename__ = 'users'
    
    id = Column(Integer, primary_key=True)
    name = Column(String(100), nullable=False)
    email = Column(String(255), unique=True, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    is_active = Column(Boolean, default=True)
""",
            "module_path": "src/models/user.py"
        }
    }


@pytest.fixture
def sample_qa_config(sample_engineer_artifacts) -> QAConfiguration:
    """Create sample QA configuration for testing."""
    return QAConfiguration(
        target_module="src/billing/tax_calculator.py",
        coverage_level=CoverageLevel.STANDARD,
        test_types=[TestType.UNIT, TestType.INTEGRATION],
        engineer_artifacts=sample_engineer_artifacts,
        generate_code_snippets=True,
        produce_bug_reports=True,
        similarity_threshold=0.8
    )


@pytest.fixture
def basic_qa_config(sample_engineer_artifacts) -> QAConfiguration:
    """Create basic QA configuration for simple tests."""
    return QAConfiguration(
        target_module="src/simple/module.py",
        coverage_level=CoverageLevel.BASIC,
        test_types=[TestType.UNIT],
        engineer_artifacts={
            "source_code": sample_engineer_artifacts["source_code"]
        },
        generate_code_snippets=False,
        produce_bug_reports=False,
    )


@pytest.fixture
def comprehensive_qa_config(sample_engineer_artifacts) -> QAConfiguration:
    """Create comprehensive QA configuration for thorough testing."""
    return QAConfiguration(
        target_module="src/complex/application/",
        coverage_level=CoverageLevel.COMPREHENSIVE,
        test_types=[TestType.UNIT, TestType.INTEGRATION, TestType.UI],
        engineer_artifacts=sample_engineer_artifacts,
        generate_code_snippets=True,
        produce_bug_reports=True,
        similarity_threshold=0.75
    )


@pytest.fixture
def mock_redis_client():
    """Create mock Redis client for isolated testing."""
    client = AsyncMock()
    client.ping = AsyncMock(return_value=True)
    client.setex = AsyncMock(return_value=True)
    client.zadd = AsyncMock(return_value=True)
    client.lpush = AsyncMock(return_value=True)
    client.lrange = AsyncMock(return_value=[])
    client.ltrim = AsyncMock(return_value=True)
    client.get = AsyncMock(return_value=None)
    client.zcard = AsyncMock(return_value=0)
    client.zrem = AsyncMock(return_value=1)
    client.delete = AsyncMock(return_value=1)
    client.keys = AsyncMock(return_value=[])
    client.publish = AsyncMock(return_value=1)
    return client


@pytest.fixture
def mock_chroma_collection():
    """Create mock ChromaDB collection for isolated testing."""
    collection = Mock()
    collection.add = Mock()
    collection.query = Mock(return_value={
        'documents': [[]],
        'metadatas': [[]],
        'distances': [[]],
        'ids': [[]]
    })
    collection.get = Mock(return_value={
        'documents': [],
        'metadatas': [],
        'ids': []
    })
    collection.delete = Mock()
    collection.count = Mock(return_value=0)
    return collection


@pytest.fixture
def mock_sqlite_connection():
    """Create mock SQLite connection for isolated testing."""
    connection = Mock()
    
    # Mock cursor operations
    cursor = Mock()
    connection.execute = Mock()
    connection.commit = Mock()
    connection.__enter__ = Mock(return_value=connection)
    connection.__exit__ = Mock(return_value=None)
    
    # Mock row factory
    connection.row_factory = Mock()
    
    return connection


# Custom markers for test categories
def pytest_configure(config):
    """Configure custom pytest markers."""
    config.addinivalue_line("markers", "mock_ollama: marks tests that mock Ollama interactions")
    config.addinivalue_line("markers", "integration: marks tests as integration tests")
    config.addinivalue_line("markers", "unit: marks tests as unit tests")
    config.addinivalue_line("markers", "slow: marks tests as slow running")
    config.addinivalue_line("markers", "memory: marks tests that require memory system")
    config.addinivalue_line("markers", "orchestrator: marks tests that require orchestrator")


# Test utilities
class TestDataGenerator:
    """Utility class for generating test data."""
    
    @staticmethod
    def generate_test_plan_data(test_id="test_123", test_type="unit"):
        """Generate test plan data for testing."""
        return {
            "test_id": test_id,
            "test_name": f"Test Plan {test_type.title()}",
            "test_type": test_type,
            "module_path": "src/test/module.py",
            "coverage_level": "standard",
            "test_cases": [
                {
                    "name": f"{test_type}_test_basic",
                    "type": test_type,
                    "description": f"Basic {test_type} test",
                    "expected_result": "Test passes successfully",
                    "priority": "high"
                }
            ],
            "prerequisites": ["Test environment setup"],
            "expected_outcomes": ["All tests pass"],
            "engineer_artifacts_refs": ["source_code"]
        }
    
    @staticmethod
    def generate_failure_signature(error_type="assertion_error"):
        """Generate failure signature for testing."""
        return {
            "error_type": error_type,
            "signature": f"{error_type}: Test assertion failed",
            "stack_trace": "Traceback (most recent call last):\n  File test.py line 10",
            "metadata": {
                "test_type": "unit",
                "module_path": "src/test/module.py",
                "timestamp": "2024-01-01T00:00:00Z"
            }
        }
    
    @staticmethod
    def generate_alert_data(priority="medium", alert_type="test_failure"):
        """Generate alert data for testing."""
        return {
            "alert_id": "alert_123",
            "alert_type": alert_type,
            "title": "Test Failure Alert",
            "message": "Test execution failed",
            "priority": priority,
            "timestamp": "2024-01-01T00:00:00Z",
            "status": "active",
            "metadata": {
                "test_id": "test_123",
                "execution_id": "exec_456"
            }
        }


@pytest.fixture
def test_data_generator():
    """Provide test data generator utility."""
    return TestDataGenerator()