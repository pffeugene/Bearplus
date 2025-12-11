import pytest
from typing import Generator
from sqlmodel import Session, SQLModel, create_engine
from sqlmodel.pool import StaticPool
from unittest.mock import Mock

from metadevdroid.memory.database import get_engine
from metadevdroid.memory.services.memory_service import MemoryService
from metadevdroid.memory.backends.vector_store import VectorStore
from metadevdroid.memory.backends.cache import CacheBackend


@pytest.fixture(name="engine")
def engine_fixture():
    """Create an in-memory SQLite engine for testing."""
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    SQLModel.metadata.create_all(engine)
    return engine


@pytest.fixture(name="session")
def session_fixture(engine) -> Generator[Session, None, None]:
    """Create a database session for testing."""
    with Session(engine) as session:
        yield session


@pytest.fixture(name="mock_vector_store")
def mock_vector_store_fixture():
    """Create a mocked vector store."""
    mock = Mock(spec=VectorStore)
    mock.is_available.return_value = True
    mock.upsert_embedding.return_value = True
    mock.query.return_value = []
    mock.delete.return_value = True
    return mock


@pytest.fixture(name="mock_cache")
def mock_cache_fixture():
    """Create a mocked cache backend."""
    mock = Mock(spec=CacheBackend)
    mock.is_available.return_value = True
    mock.get.return_value = None
    mock.set.return_value = True
    mock.delete.return_value = True
    mock.invalidate_pattern.return_value = True
    return mock


@pytest.fixture(name="memory_service")
def memory_service_fixture(session, mock_vector_store, mock_cache):
    """Create a memory service with mocked backends."""
    return MemoryService(
        session=session,
        vector_store=mock_vector_store,
        cache=mock_cache
    )


@pytest.fixture(name="memory_service_no_backends")
def memory_service_no_backends_fixture(session):
    """Create a memory service without vector store or cache."""
    return MemoryService(
        session=session,
        vector_store=None,
        cache=None
    )
