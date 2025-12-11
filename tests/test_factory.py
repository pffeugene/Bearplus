import pytest
from unittest.mock import patch
from sqlmodel import Session, SQLModel, create_engine
from sqlmodel.pool import StaticPool

from metadevdroid.memory.services.factory import create_memory_service
from metadevdroid.config.settings import Settings


@pytest.fixture
def test_session():
    """Create a test database session."""
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    SQLModel.metadata.create_all(engine)
    with Session(engine) as session:
        yield session


def test_create_memory_service_with_session(test_session):
    """Test creating memory service with provided session."""
    service = create_memory_service(session=test_session)
    
    assert service is not None
    assert service.session == test_session
    assert service.vector_store is not None
    assert service.cache is not None


@patch('metadevdroid.memory.services.factory.get_session')
def test_create_memory_service_without_session(mock_get_session, test_session):
    """Test creating memory service without provided session."""
    mock_get_session.return_value = iter([test_session])
    
    service = create_memory_service()
    
    assert service is not None
    assert service.session is not None


@patch('metadevdroid.memory.services.factory.settings')
def test_create_memory_service_with_backends_enabled(mock_settings, test_session):
    """Test creating memory service with backends enabled."""
    mock_settings.chroma_enabled = True
    mock_settings.redis_enabled = True
    mock_settings.chroma_persist_directory = "./test_chroma"
    mock_settings.chroma_collection_name = "test"
    mock_settings.redis_url = "redis://localhost:6379"
    mock_settings.cache_ttl = 3600
    
    service = create_memory_service(session=test_session)
    
    assert service is not None
    assert service.vector_store is not None
    assert service.cache is not None
