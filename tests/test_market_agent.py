"""Unit tests for Market Analyst Agent."""

import pytest
from unittest.mock import Mock, patch, AsyncMock
from datetime import datetime

from metadevdroid.agents.market import MarketAnalystAgent


@pytest.fixture
def market_agent():
    """Create a market analyst agent for testing."""
    return MarketAnalystAgent(
        agent_id="test_agent_123",
        name="TestMarketAgent",
        config={"llm_model": "llama2", "llm_base_url": "http://localhost:11434"}
    )


@pytest.mark.asyncio
async def test_agent_initialization(market_agent):
    """Test agent initialization."""
    assert market_agent.agent_id == "test_agent_123"
    assert market_agent.name == "TestMarketAgent"
    assert market_agent.llm_model == "llama2"
    assert market_agent.llm_base_url == "http://localhost:11434"


@pytest.mark.asyncio
async def test_validate_inputs_valid(market_agent):
    """Test input validation with valid inputs."""
    inputs = {
        "target_domain": "AI SaaS",
        "competitors": ["OpenAI", "Anthropic"],
        "analysis_depth": "detailed"
    }
    
    is_valid = await market_agent.validate_inputs(inputs)
    assert is_valid is True


@pytest.mark.asyncio
async def test_validate_inputs_missing_domain(market_agent):
    """Test input validation with missing target domain."""
    inputs = {
        "competitors": ["OpenAI"],
    }
    
    is_valid = await market_agent.validate_inputs(inputs)
    assert is_valid is False


@pytest.mark.asyncio
async def test_validate_inputs_invalid_competitors(market_agent):
    """Test input validation with invalid competitors type."""
    inputs = {
        "target_domain": "AI SaaS",
        "competitors": "OpenAI",  # Should be a list
    }
    
    is_valid = await market_agent.validate_inputs(inputs)
    assert is_valid is False


@pytest.mark.asyncio
async def test_execute_full_analysis(market_agent):
    """Test full market analysis execution."""
    inputs = {
        "target_domain": "AI SaaS",
        "competitors": ["OpenAI", "Anthropic"],
        "analysis_depth": "detailed",
        "include_trends": True,
        "include_competitors": True,
        "include_niches": True,
    }
    
    results = await market_agent.execute(inputs)
    
    assert results["status"] == "success"
    assert "analysis_id" in results
    assert results["target_domain"] == "AI SaaS"
    assert "market_trends" in results
    assert "competitor_analysis" in results
    assert "niche_opportunities" in results
    assert "timestamp" in results
    
    # Check metadata
    assert results["metadata"]["agent_id"] == "test_agent_123"
    assert results["metadata"]["agent_name"] == "TestMarketAgent"


@pytest.mark.asyncio
async def test_execute_trends_only(market_agent):
    """Test execution with only trend analysis."""
    inputs = {
        "target_domain": "FinTech",
        "analysis_depth": "quick",
        "include_trends": True,
        "include_competitors": False,
        "include_niches": False,
    }
    
    results = await market_agent.execute(inputs)
    
    assert results["status"] == "success"
    assert "market_trends" in results
    assert "competitor_analysis" not in results
    assert "niche_opportunities" not in results


@pytest.mark.asyncio
async def test_execute_invalid_inputs(market_agent):
    """Test execution with invalid inputs."""
    inputs = {
        "competitors": ["OpenAI"],  # Missing target_domain
    }
    
    results = await market_agent.execute(inputs)
    
    assert results["status"] == "error"
    assert "error" in results


@pytest.mark.asyncio
async def test_market_trends_analysis(market_agent):
    """Test market trends analysis."""
    trends = await market_agent._analyze_market_trends("E-commerce", "detailed")
    
    assert "summary" in trends
    assert "depth" in trends
    assert trends["depth"] == "detailed"
    
    # Check for expected fields in mock data
    if "market_size" in trends:
        assert isinstance(trends["market_size"], str)


@pytest.mark.asyncio
async def test_competitor_analysis(market_agent):
    """Test competitor analysis."""
    competitors = ["Amazon", "Shopify", "BigCommerce"]
    analysis = await market_agent._analyze_competitors("E-commerce", competitors, "detailed")
    
    assert "summary" in analysis
    assert "depth" in analysis
    assert analysis["depth"] == "detailed"
    
    # Check competitor data structure
    if "competitors" in analysis:
        for comp in analysis["competitors"]:
            assert "name" in comp
            assert "market_position" in comp
            assert "strengths" in comp
            assert "weaknesses" in comp


@pytest.mark.asyncio
async def test_niche_discovery(market_agent):
    """Test niche opportunity discovery."""
    niches = await market_agent._discover_niches("HealthTech", "quick")
    
    assert "summary" in niches
    assert "depth" in niches
    assert niches["depth"] == "quick"
    
    # Check niche data structure
    if "niches" in niches:
        for niche in niches["niches"]:
            assert "name" in niche
            assert "description" in niche
            assert "opportunity_score" in niche
            assert "rationale" in niche


def test_get_metadata(market_agent):
    """Test getting agent metadata."""
    metadata = market_agent.get_metadata()
    
    assert metadata["agent_id"] == "test_agent_123"
    assert metadata["name"] == "TestMarketAgent"
    assert metadata["type"] == "MarketAnalystAgent"
    assert "created_at" in metadata
    assert "config" in metadata


def test_state_management(market_agent):
    """Test agent state management."""
    # Update state
    market_agent.update_state("test_key", "test_value")
    assert market_agent.get_state("test_key") == "test_value"
    
    # Get non-existent key with default
    assert market_agent.get_state("nonexistent", "default") == "default"
    
    # Get non-existent key without default
    assert market_agent.get_state("nonexistent") is None


def test_get_supported_analyses(market_agent):
    """Test getting supported analysis types."""
    analyses = market_agent.get_supported_analyses()
    
    assert isinstance(analyses, list)
    assert "market_trends" in analyses
    assert "competitor_analysis" in analyses
    assert "niche_discovery" in analyses


@pytest.mark.asyncio
async def test_execute_with_mocked_llm(market_agent):
    """Test execution with mocked LLM responses."""
    # Mock the LLM
    mock_llm = Mock()
    mock_llm.invoke = Mock(return_value="Mocked LLM response with detailed market analysis")
    market_agent.llm = mock_llm
    
    inputs = {
        "target_domain": "Cloud Computing",
        "competitors": ["AWS", "Azure", "GCP"],
        "include_trends": True,
        "include_competitors": True,
        "include_niches": True,
    }
    
    results = await market_agent.execute(inputs)
    
    assert results["status"] == "success"
    # LLM should have been called multiple times (trends, competitors, niches)
    assert mock_llm.invoke.call_count >= 1


@pytest.mark.asyncio
async def test_agent_handles_llm_errors(market_agent):
    """Test that agent handles LLM errors gracefully."""
    # Mock LLM to raise an exception
    mock_llm = Mock()
    mock_llm.invoke = Mock(side_effect=Exception("LLM connection failed"))
    market_agent.llm = mock_llm
    
    inputs = {
        "target_domain": "AI SaaS",
        "include_trends": True,
    }
    
    results = await market_agent.execute(inputs)
    
    # Should still return success but with error in the trends data
    assert results["status"] == "success"
    if "market_trends" in results:
        assert "error" in results["market_trends"] or "summary" in results["market_trends"]
