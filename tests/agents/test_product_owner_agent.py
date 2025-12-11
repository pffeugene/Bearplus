"""Tests for ProductOwnerAgent."""

import pytest

from metadevdroid.agents.product_owner_agent import ProductOwnerAgent
from metadevdroid.models.schemas import AgentRunStatus, PRDArtifact


@pytest.mark.asyncio
async def test_product_owner_agent_initialization(mock_llm_with_json, shared_memory):
    """Test agent initialization."""
    agent = ProductOwnerAgent(llm=mock_llm_with_json, memory=shared_memory)

    assert agent.name == "ProductOwnerAgent"
    assert agent.memory is shared_memory
    assert agent.llm is mock_llm_with_json
    assert agent.enable_web_search is False


@pytest.mark.asyncio
async def test_product_owner_agent_run_with_memory(
    product_owner_agent, shared_memory, sample_project_brief
):
    """Test agent run with memory persistence."""
    run_id = shared_memory.create_run(agent_type="product_owner")

    input_data = {"project_brief": sample_project_brief, "run_id": run_id}

    output = await product_owner_agent.run(input_data)

    assert "prd_artifact" in output
    assert "run_id" in output
    assert output["run_id"] == run_id

    prd = output["prd_artifact"]
    assert isinstance(prd, PRDArtifact)
    assert prd.project_name
    assert prd.executive_summary
    assert prd.target_audience
    assert len(prd.personas) > 0
    assert len(prd.requirements) > 0
    assert len(prd.success_metrics) > 0

    run_record = shared_memory.get_run(run_id)
    assert run_record is not None
    assert run_record.status == AgentRunStatus.COMPLETED
    assert run_record.prd_artifact is not None


@pytest.mark.asyncio
async def test_product_owner_agent_run_without_run_id(
    product_owner_agent, sample_project_brief
):
    """Test agent run without pre-created run_id."""
    input_data = {"project_brief": sample_project_brief}

    output = await product_owner_agent.run(input_data)

    assert "prd_artifact" in output
    prd = output["prd_artifact"]
    assert isinstance(prd, PRDArtifact)
    assert prd.project_name


@pytest.mark.asyncio
async def test_product_owner_agent_missing_project_brief(product_owner_agent):
    """Test agent run with missing project brief."""
    input_data = {}

    with pytest.raises(ValueError, match="project_brief is required"):
        await product_owner_agent.run(input_data)


@pytest.mark.asyncio
async def test_product_owner_agent_empty_project_brief(product_owner_agent):
    """Test agent run with empty project brief."""
    input_data = {"project_brief": ""}

    with pytest.raises(ValueError, match="project_brief is required"):
        await product_owner_agent.run(input_data)


@pytest.mark.asyncio
async def test_product_owner_agent_error_handling(shared_memory, mock_llm_with_json):
    """Test agent error handling and status update."""
    agent = ProductOwnerAgent(llm=mock_llm_with_json, memory=shared_memory)

    mock_llm_with_json.invoke.side_effect = Exception("LLM error")

    run_id = shared_memory.create_run(agent_type="product_owner")
    input_data = {"project_brief": "Test project", "run_id": run_id}

    with pytest.raises(Exception, match="LLM error"):
        await agent.run(input_data)

    run_record = shared_memory.get_run(run_id)
    assert run_record.status == AgentRunStatus.FAILED
    assert "LLM error" in run_record.error_message


@pytest.mark.asyncio
async def test_gather_market_context(product_owner_agent, sample_project_brief):
    """Test market context gathering."""
    context = await product_owner_agent._gather_market_context(sample_project_brief)

    assert isinstance(context, str)
    assert len(context) > 0


@pytest.mark.asyncio
async def test_generate_personas(product_owner_agent, sample_project_brief):
    """Test persona generation."""
    target_audience = "Remote teams and distributed workforces"
    personas = await product_owner_agent._generate_personas(sample_project_brief, target_audience)

    assert isinstance(personas, list)
    assert len(personas) > 0
    assert all(hasattr(p, "name") for p in personas)
    assert all(hasattr(p, "description") for p in personas)
    assert all(hasattr(p, "goals") for p in personas)


@pytest.mark.asyncio
async def test_generate_requirements(product_owner_agent, sample_project_brief):
    """Test requirements generation."""
    from metadevdroid.models.schemas import Persona

    personas = [
        Persona(
            name="Test User",
            description="A test user",
            goals=["Goal 1"],
            pain_points=["Pain 1"],
            characteristics={},
        )
    ]

    requirements = await product_owner_agent._generate_requirements(sample_project_brief, personas)

    assert isinstance(requirements, list)
    assert len(requirements) > 0
    assert all(hasattr(r, "id") for r in requirements)
    assert all(hasattr(r, "title") for r in requirements)
    assert all(hasattr(r, "priority") for r in requirements)


@pytest.mark.asyncio
async def test_generate_success_metrics(product_owner_agent, sample_project_brief):
    """Test success metrics generation."""
    from metadevdroid.models.schemas import Requirement

    requirements = [
        Requirement(
            id="REQ-001",
            title="Test Requirement",
            description="A test requirement",
            priority="high",
            category="functional",
        )
    ]

    metrics = await product_owner_agent._generate_success_metrics(sample_project_brief, requirements)

    assert isinstance(metrics, list)
    assert len(metrics) > 0
    assert all(hasattr(m, "name") for m in metrics)
    assert all(hasattr(m, "target") for m in metrics)


@pytest.mark.asyncio
async def test_web_search_stub(product_owner_agent):
    """Test web search stub."""
    result = product_owner_agent._perform_web_search("test query")

    assert isinstance(result, str)
    assert "not yet implemented" in result.lower()


@pytest.mark.asyncio
async def test_web_search_enabled(mock_llm_with_json, shared_memory, sample_project_brief):
    """Test agent with web search enabled."""
    agent = ProductOwnerAgent(
        llm=mock_llm_with_json, memory=shared_memory, enable_web_search=True
    )

    context = await agent._gather_market_context(sample_project_brief)

    assert isinstance(context, str)
    assert "Web Research Findings" in context or len(context) > 0
