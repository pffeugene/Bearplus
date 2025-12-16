"""Unit tests for Agent Orchestrator."""

import pytest
from unittest.mock import Mock, AsyncMock, patch
from datetime import datetime

from metadevdroid.orchestrator.graph import AgentOrchestrator, AgentState
from metadevdroid.agents.market import MarketAnalystAgent
from metadevdroid.shared_memory.memory_manager import SharedMemoryManager


@pytest.fixture
def memory_manager():
    """Create a test memory manager."""
    return SharedMemoryManager(
        sqlite_path=":memory:",
        chroma_path="data/test_chroma",
        redis_host="localhost",
    )


@pytest.fixture
def orchestrator(memory_manager):
    """Create a test orchestrator."""
    return AgentOrchestrator(memory_manager=memory_manager)


@pytest.fixture
def market_agent():
    """Create a test market agent."""
    return MarketAnalystAgent(agent_id="test_market_agent", name="TestMarketAgent")


def test_orchestrator_initialization(orchestrator):
    """Test orchestrator initialization."""
    assert orchestrator is not None
    assert orchestrator.memory_manager is not None
    assert len(orchestrator.agents) == 0
    assert orchestrator.workflow_compiled is False


def test_register_agent(orchestrator, market_agent):
    """Test registering an agent."""
    node_name = orchestrator.register_agent(market_agent, "market_analyst")
    
    assert node_name == "market_analyst"
    assert "market_analyst" in orchestrator.agents
    assert orchestrator.agents["market_analyst"] == market_agent
    assert orchestrator.workflow_compiled is False


def test_register_multiple_agents(orchestrator):
    """Test registering multiple agents."""
    agent1 = MarketAnalystAgent(agent_id="agent1", name="Agent1")
    agent2 = MarketAnalystAgent(agent_id="agent2", name="Agent2")
    
    orchestrator.register_agent(agent1, "agent_1")
    orchestrator.register_agent(agent2, "agent_2")
    
    assert len(orchestrator.agents) == 2
    assert "agent_1" in orchestrator.agents
    assert "agent_2" in orchestrator.agents


def test_register_agent_default_name(orchestrator, market_agent):
    """Test registering agent with default name."""
    node_name = orchestrator.register_agent(market_agent)
    
    assert node_name == market_agent.name
    assert market_agent.name in orchestrator.agents


def test_build_sequential_workflow(orchestrator):
    """Test building a sequential workflow."""
    agent1 = MarketAnalystAgent(agent_id="agent1", name="Agent1")
    agent2 = MarketAnalystAgent(agent_id="agent2", name="Agent2")
    
    orchestrator.register_agent(agent1, "agent_1")
    orchestrator.register_agent(agent2, "agent_2")
    
    workflow = orchestrator.build_sequential_workflow(["agent_1", "agent_2"])
    
    assert workflow is not None
    assert orchestrator.workflow_compiled is True
    assert orchestrator.graph is not None


def test_build_sequential_workflow_with_start_agent(orchestrator):
    """Test building sequential workflow with custom start agent."""
    agent1 = MarketAnalystAgent(agent_id="agent1", name="Agent1")
    agent2 = MarketAnalystAgent(agent_id="agent2", name="Agent2")
    
    orchestrator.register_agent(agent1, "agent_1")
    orchestrator.register_agent(agent2, "agent_2")
    
    workflow = orchestrator.build_sequential_workflow(
        ["agent_1", "agent_2"],
        start_agent="agent_1"
    )
    
    assert workflow is not None
    assert orchestrator.workflow_compiled is True


def test_build_sequential_workflow_unregistered_agent(orchestrator):
    """Test building workflow with unregistered agent raises error."""
    agent1 = MarketAnalystAgent(agent_id="agent1", name="Agent1")
    orchestrator.register_agent(agent1, "agent_1")
    
    with pytest.raises(ValueError, match="Agent 'agent_2' not registered"):
        orchestrator.build_sequential_workflow(["agent_1", "agent_2"])


def test_build_parallel_workflow(orchestrator):
    """Test building a parallel workflow."""
    agent1 = MarketAnalystAgent(agent_id="agent1", name="Agent1")
    agent2 = MarketAnalystAgent(agent_id="agent2", name="Agent2")
    agent3 = MarketAnalystAgent(agent_id="agent3", name="Agent3")
    
    orchestrator.register_agent(agent1, "agent_1")
    orchestrator.register_agent(agent2, "agent_2")
    orchestrator.register_agent(agent3, "agent_3")
    
    # Create two parallel groups
    workflow = orchestrator.build_parallel_workflow([
        ["agent_1", "agent_2"],  # First group runs in parallel
        ["agent_3"]              # Second group runs after first completes
    ])
    
    assert workflow is not None
    assert orchestrator.workflow_compiled is True


@pytest.mark.asyncio
async def test_execute_agent_directly(orchestrator, market_agent):
    """Test executing a single agent directly."""
    orchestrator.register_agent(market_agent, "market_analyst")
    
    inputs = {
        "target_domain": "AI SaaS",
        "competitors": ["OpenAI"],
        "analysis_depth": "quick",
    }
    
    results = await orchestrator.execute_agent("market_analyst", inputs)
    
    assert results is not None
    assert results["status"] == "success"
    assert "analysis_id" in results
    assert results["target_domain"] == "AI SaaS"


@pytest.mark.asyncio
async def test_execute_agent_not_found(orchestrator):
    """Test executing non-existent agent raises error."""
    inputs = {"target_domain": "AI SaaS"}
    
    with pytest.raises(ValueError, match="Agent 'nonexistent' not registered"):
        await orchestrator.execute_agent("nonexistent", inputs)


@pytest.mark.asyncio
async def test_execute_workflow_sequential(orchestrator, market_agent):
    """Test executing a sequential workflow."""
    orchestrator.register_agent(market_agent, "market_analyst")
    
    inputs = {
        "target_domain": "FinTech",
        "analysis_depth": "quick",
    }
    
    final_state = await orchestrator.execute_workflow(inputs, workflow_type="sequential")
    
    assert final_state is not None
    assert "inputs" in final_state
    assert "execution_log" in final_state
    assert len(final_state["execution_log"]) > 0
    assert "started_at" in final_state
    assert "completed_at" in final_state


@pytest.mark.asyncio
async def test_execute_workflow_stores_results(orchestrator, market_agent):
    """Test that workflow execution stores results in shared memory."""
    orchestrator.register_agent(market_agent, "market_analyst")
    
    inputs = {
        "target_domain": "E-commerce",
        "competitors": ["Amazon", "Shopify"],
        "analysis_depth": "quick",
    }
    
    final_state = await orchestrator.execute_workflow(inputs)
    
    # Check that results were stored
    assert "market_analyst_results" in final_state
    results = final_state["market_analyst_results"]
    assert results["status"] == "success"
    
    # Check that it was logged
    assert any(log["agent"] == "market_analyst" for log in final_state["execution_log"])


def test_get_agent(orchestrator, market_agent):
    """Test getting a registered agent."""
    orchestrator.register_agent(market_agent, "market_analyst")
    
    retrieved_agent = orchestrator.get_agent("market_analyst")
    
    assert retrieved_agent is not None
    assert retrieved_agent == market_agent


def test_get_agent_not_found(orchestrator):
    """Test getting non-existent agent returns None."""
    retrieved_agent = orchestrator.get_agent("nonexistent")
    assert retrieved_agent is None


def test_list_agents(orchestrator):
    """Test listing all registered agents."""
    agent1 = MarketAnalystAgent(agent_id="agent1", name="Agent1")
    agent2 = MarketAnalystAgent(agent_id="agent2", name="Agent2")
    
    orchestrator.register_agent(agent1, "agent_1")
    orchestrator.register_agent(agent2, "agent_2")
    
    agents = orchestrator.list_agents()
    
    assert len(agents) == 2
    assert "agent_1" in agents
    assert "agent_2" in agents


def test_list_agents_empty(orchestrator):
    """Test listing agents when none are registered."""
    agents = orchestrator.list_agents()
    assert len(agents) == 0
    assert agents == []


@pytest.mark.asyncio
async def test_agent_node_handles_errors(orchestrator, market_agent):
    """Test that agent node handles execution errors gracefully."""
    # Mock the agent to raise an error
    original_execute = market_agent.execute
    
    async def failing_execute(inputs):
        raise Exception("Test error")
    
    market_agent.execute = failing_execute
    
    orchestrator.register_agent(market_agent, "market_analyst")
    
    inputs = {"target_domain": "Test"}
    
    final_state = await orchestrator.execute_workflow(inputs)
    
    # Should have error in state
    assert "market_analyst_error" in final_state
    
    # Should have error logged
    error_logs = [log for log in final_state["execution_log"] if log["status"] == "error"]
    assert len(error_logs) > 0
    
    # Restore original method
    market_agent.execute = original_execute


@pytest.mark.asyncio
async def test_memory_manager_integration(orchestrator, market_agent, memory_manager):
    """Test integration with memory manager."""
    orchestrator.register_agent(market_agent, "market_analyst")
    
    inputs = {
        "target_domain": "Healthcare",
        "analysis_depth": "quick",
    }
    
    results = await orchestrator.execute_agent("market_analyst", inputs)
    analysis_id = results["analysis_id"]
    
    # Retrieve from memory manager
    stored_analysis = memory_manager.get_analysis(analysis_id)
    
    assert stored_analysis is not None
    assert stored_analysis["target_domain"] == "Healthcare"
