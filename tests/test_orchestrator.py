"""Orchestrator tests."""
import pytest
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.orm import sessionmaker

from app.models import Base
from app.orchestrator.orchestrator import Orchestrator


@pytest.fixture
async def test_db():
    """Create test database."""
    engine = create_async_engine(
        "sqlite+aiosqlite:///:memory:",
        echo=False,
    )

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    async_session_maker = sessionmaker(
        engine,
        class_=AsyncSession,
        expire_on_commit=False,
    )

    async with async_session_maker() as session:
        yield session

    await engine.dispose()


@pytest.mark.asyncio
async def test_orchestrator_initialization(test_db):
    """Test orchestrator initialization."""
    orchestrator = Orchestrator(test_db)
    assert len(orchestrator.agents) == 10


@pytest.mark.asyncio
async def test_get_agent_types(test_db):
    """Test getting available agent types."""
    orchestrator = Orchestrator(test_db)
    agents = await orchestrator.get_agent_types()
    assert len(agents) == 10
    assert "agent_1" in agents
    assert "agent_10" in agents


@pytest.mark.asyncio
async def test_orchestrator_has_all_agents(test_db):
    """Test orchestrator has all 10 agents."""
    orchestrator = Orchestrator(test_db)
    expected_agents = [f"agent_{i}" for i in range(1, 11)]
    for agent_type in expected_agents:
        assert agent_type in orchestrator.agents
