"""Test configuration for MetaDevDroid."""

import pytest
import asyncio
from unittest.mock import Mock, AsyncMock

from metadevdroid.config import get_settings


@pytest.fixture(scope="session")
def event_loop():
    """Create an instance of the default event loop for the test session."""
    loop = asyncio.get_event_loop_policy().new_event_loop()
    yield loop
    loop.close()


@pytest.fixture
def settings():
    """Get test settings."""
    return get_settings()


@pytest.fixture
def mock_ollama_client():
    """Mock Ollama client for testing."""
    mock_client = Mock()
    mock_client.chat = AsyncMock(return_value={
        "message": {
            "content": "Test response from mock Ollama"
        }
    })
    return mock_client


@pytest.fixture
def mock_chroma_client():
    """Mock ChromaDB client for testing."""
    mock_client = Mock()
    mock_collection = Mock()
    mock_client.get_or_create_collection.return_value = mock_collection
    mock_collection.add.return_value = None
    mock_collection.query.return_value = {
        "documents": [["Test document content"]],
        "metadatas": [[{"source": "test"}]],
        "distances": [[0.1]]
    }
    return mock_client


@pytest.fixture
def mock_redis_client():
    """Mock Redis client for testing."""
    mock_client = Mock()
    mock_client.get = AsyncMock(return_value=None)
    mock_client.set = AsyncMock(return_value=True)
    mock_client.setex = AsyncMock(return_value=True)
    mock_client.delete = AsyncMock(return_value=1)
    mock_client.exists = AsyncMock(return_value=1)
    mock_client.keys = AsyncMock(return_value=[])
    mock_client.close = AsyncMock()
    return mock_client


@pytest.fixture(autouse=True)
def setup_test_logging():
    """Setup logging for tests."""
    import structlog
    import logging

    # Minimal setup for tests that works with newer structlog versions
    structlog.configure(
        processors=[
            structlog.processors.add_log_level,
            structlog.processors.TimeStamper(fmt="iso"),
            structlog.processors.StackInfoRenderer(),
            structlog.processors.format_exc_info,
            structlog.dev.ConsoleRenderer(),
        ],
        wrapper_class=structlog.make_filtering_bound_logger(logging.WARNING),
        context_class=dict,
        logger_factory=structlog.WriteLoggerFactory(),
        cache_logger_on_first_use=True,
    )


@pytest.fixture
def sample_code():
    """Sample code for testing."""
    return """
def hello_world():
    print("Hello, World!")
    return "Hello"

class TestClass:
    def __init__(self, name):
        self.name = name
    
    def greet(self):
        return f"Hello, {self.name}!"
    """


@pytest.fixture
def sample_documents():
    """Sample documents for testing."""
    return [
        "This is a test document about Python programming.",
        "Another document discussing web development with FastAPI.",
        "A third document about AI and machine learning concepts."
    ]


@pytest.fixture
def sample_metadata():
    """Sample metadata for testing."""
    return [
        {"source": "python_docs", "type": "programming"},
        {"source": "web_dev", "type": "framework"},
        {"source": "ai_docs", "type": "machine_learning"}
    ]