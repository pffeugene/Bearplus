"""Tests for OrchestratorPipeline."""

import pytest

from metadevdroid.agents.product_owner_agent import ProductOwnerAgent
from metadevdroid.models.schemas import AgentRunStatus
from metadevdroid.orchestrator.pipeline import OrchestratorPipeline


def test_orchestrator_initialization(shared_memory):
    """Test orchestrator initialization."""
    orchestrator = OrchestratorPipeline(memory=shared_memory)

    assert orchestrator.memory is shared_memory
    assert len(orchestrator.stages) == 0


def test_add_stage(orchestrator, mock_llm_with_json):
    """Test adding a stage to the orchestrator."""
    agent = ProductOwnerAgent(llm=mock_llm_with_json)
    orchestrator.add_stage(agent)

    assert len(orchestrator.stages) == 1
    assert orchestrator.stages[0] is agent


def test_register_product_owner_stage(orchestrator, mock_llm_with_json):
    """Test registering Product Owner stage."""
    agent = orchestrator.register_product_owner_stage(llm=mock_llm_with_json)

    assert isinstance(agent, ProductOwnerAgent)
    assert len(orchestrator.stages) == 1
    assert orchestrator.get_stage_names() == ["ProductOwnerAgent"]


def test_register_product_owner_stage_with_agent(orchestrator, mock_llm_with_json, shared_memory):
    """Test registering Product Owner stage with custom agent."""
    custom_agent = ProductOwnerAgent(llm=mock_llm_with_json, memory=shared_memory)
    returned_agent = orchestrator.register_product_owner_stage(custom_agent)

    assert returned_agent is custom_agent
    assert len(orchestrator.stages) == 1


@pytest.mark.asyncio
async def test_run_product_owner_stage(orchestrator, mock_llm_with_json, sample_project_brief):
    """Test running Product Owner stage."""
    agent = ProductOwnerAgent(llm=mock_llm_with_json, memory=orchestrator.memory)
    orchestrator.add_stage(agent)

    output = await orchestrator.run_product_owner_stage(sample_project_brief)

    assert "prd_artifact" in output
    assert "run_id" in output
    assert output["prd_artifact"] is not None


@pytest.mark.asyncio
async def test_run_product_owner_stage_auto_register(orchestrator, mock_llm_with_json, sample_project_brief):
    """Test running Product Owner stage with auto-registration."""
    assert len(orchestrator.stages) == 0

    orchestrator.register_product_owner_stage(llm=mock_llm_with_json)
    output = await orchestrator.run_product_owner_stage(sample_project_brief)

    assert len(orchestrator.stages) == 1
    assert "prd_artifact" in output


@pytest.mark.asyncio
async def test_run_product_owner_stage_with_context(
    orchestrator, mock_llm_with_json, sample_project_brief
):
    """Test running Product Owner stage with additional context."""
    agent = ProductOwnerAgent(llm=mock_llm_with_json, memory=orchestrator.memory)
    orchestrator.add_stage(agent)

    additional_context = {"user_id": "test-user", "priority": "high"}

    output = await orchestrator.run_product_owner_stage(sample_project_brief, additional_context)

    assert "prd_artifact" in output
    assert "run_id" in output

    run_id = output["run_id"]
    run_record = orchestrator.memory.get_run(run_id)
    assert run_record.metadata.get("user_id") == "test-user"


@pytest.mark.asyncio
async def test_run_product_owner_stage_error_handling(orchestrator, shared_memory, mock_llm_with_json):
    """Test error handling in Product Owner stage."""
    mock_llm_with_json.invoke.side_effect = Exception("Test error")

    agent = ProductOwnerAgent(llm=mock_llm_with_json, memory=shared_memory)
    orchestrator.add_stage(agent)

    with pytest.raises(Exception, match="Test error"):
        await orchestrator.run_product_owner_stage("Test brief")


@pytest.mark.asyncio
async def test_full_pipeline_single_stage(orchestrator, mock_llm_with_json, sample_project_brief):
    """Test full pipeline with single stage."""
    agent = ProductOwnerAgent(llm=mock_llm_with_json, memory=orchestrator.memory)
    orchestrator.add_stage(agent)

    output = await orchestrator.run_full_pipeline(sample_project_brief)

    assert "project_brief" in output
    assert "prd_artifact" in output


def test_get_stage_count(orchestrator, mock_llm_with_json):
    """Test getting stage count."""
    assert orchestrator.get_stage_count() == 0

    orchestrator.register_product_owner_stage(llm=mock_llm_with_json)
    assert orchestrator.get_stage_count() == 1


def test_get_stage_names(orchestrator, mock_llm_with_json):
    """Test getting stage names."""
    assert orchestrator.get_stage_names() == []

    orchestrator.register_product_owner_stage(llm=mock_llm_with_json)
    assert orchestrator.get_stage_names() == ["ProductOwnerAgent"]


@pytest.mark.asyncio
async def test_orchestrator_persistence(orchestrator, mock_llm_with_json, sample_project_brief):
    """Test that orchestrator properly persists data."""
    agent = ProductOwnerAgent(llm=mock_llm_with_json, memory=orchestrator.memory)
    orchestrator.add_stage(agent)

    output = await orchestrator.run_product_owner_stage(sample_project_brief)
    run_id = output["run_id"]

    run_record = orchestrator.memory.get_run(run_id)
    assert run_record is not None
    assert run_record.status == AgentRunStatus.COMPLETED
    assert run_record.prd_artifact is not None
    assert run_record.prd_artifact.project_name
