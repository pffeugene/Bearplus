"""Agent tests."""
import pytest

from app.agents.agent_1 import Agent1
from app.agents.agent_2 import Agent2
from app.agents.agent_3 import Agent3


@pytest.mark.asyncio
async def test_agent_1_execution():
    """Test Agent 1 execution."""
    agent = Agent1()
    result = await agent.execute({})
    assert result["status"] == "completed"
    assert "records_ingested" in result


@pytest.mark.asyncio
async def test_agent_2_execution():
    """Test Agent 2 execution."""
    agent = Agent2()
    result = await agent.execute({})
    assert result["status"] == "completed"
    assert "validation_passed" in result


@pytest.mark.asyncio
async def test_agent_3_execution():
    """Test Agent 3 execution."""
    agent = Agent3()
    result = await agent.execute({})
    assert result["status"] == "completed"
    assert "records_transformed" in result


@pytest.mark.asyncio
async def test_agent_type():
    """Test agent type."""
    agent = Agent1()
    assert agent.agent_type == "agent_1"


@pytest.mark.asyncio
async def test_agent_validate_input():
    """Test agent input validation."""
    agent = Agent1()
    valid = await agent.validate_input({})
    assert valid is True
