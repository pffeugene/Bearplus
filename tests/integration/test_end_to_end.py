"""End-to-end integration tests."""

import pytest

from metadevdroid.agents.product_owner_agent import ProductOwnerAgent
from metadevdroid.models.schemas import AgentRunStatus
from metadevdroid.orchestrator.pipeline import OrchestratorPipeline


@pytest.mark.asyncio
async def test_complete_workflow(mock_llm_with_json, shared_memory, sample_project_brief):
    """Test complete workflow from agent to persistence."""
    orchestrator = OrchestratorPipeline(memory=shared_memory)
    agent = ProductOwnerAgent(llm=mock_llm_with_json, memory=shared_memory)
    orchestrator.add_stage(agent)

    output = await orchestrator.run_product_owner_stage(sample_project_brief)

    run_id = output["run_id"]
    assert run_id is not None

    run_record = shared_memory.get_run(run_id)
    assert run_record is not None
    assert run_record.status == AgentRunStatus.COMPLETED
    assert run_record.prd_artifact is not None

    prd = run_record.prd_artifact
    assert prd.project_name
    assert prd.executive_summary
    assert len(prd.personas) > 0
    assert len(prd.requirements) > 0
    assert len(prd.success_metrics) > 0


@pytest.mark.asyncio
async def test_agent_to_orchestrator_to_api(test_client, sample_project_brief):
    """Test full stack from API to agent to persistence."""
    response = test_client.post(
        "/api/v1/agents/product-owner/run",
        json={"project_brief": sample_project_brief},
    )

    assert response.status_code == 200
    data = response.json()
    run_id = data["run_id"]

    get_response = test_client.get(f"/api/v1/agents/product-owner/runs/{run_id}")
    assert get_response.status_code == 200
    get_data = get_response.json()

    assert get_data["status"] == "completed"
    assert get_data["prd_artifact"] is not None

    artifacts_response = test_client.get(f"/api/v1/agents/product-owner/artifacts/{run_id}")
    assert artifacts_response.status_code == 200
    artifacts = artifacts_response.json()

    assert artifacts["project_name"]
    assert len(artifacts["personas"]) > 0
    assert len(artifacts["requirements"]) > 0


@pytest.mark.asyncio
async def test_multiple_runs_persistence(mock_llm_with_json, shared_memory):
    """Test multiple runs are properly persisted."""
    orchestrator = OrchestratorPipeline(memory=shared_memory)
    agent = ProductOwnerAgent(llm=mock_llm_with_json, memory=shared_memory)
    orchestrator.add_stage(agent)

    briefs = [
        "Build a social media app",
        "Create an e-commerce platform",
        "Develop a fitness tracker",
    ]

    run_ids = []
    for brief in briefs:
        output = await orchestrator.run_product_owner_stage(brief)
        run_ids.append(output["run_id"])

    runs = shared_memory.list_runs(agent_type="product_owner")
    assert len(runs) >= 3

    for run_id in run_ids:
        run = shared_memory.get_run(run_id)
        assert run is not None
        assert run.status == AgentRunStatus.COMPLETED


@pytest.mark.asyncio
async def test_search_after_multiple_runs(mock_llm_with_json, shared_memory):
    """Test semantic search across multiple PRDs."""
    orchestrator = OrchestratorPipeline(memory=shared_memory)
    agent = ProductOwnerAgent(llm=mock_llm_with_json, memory=shared_memory)
    orchestrator.add_stage(agent)

    await orchestrator.run_product_owner_stage("Build a task management app")
    await orchestrator.run_product_owner_stage("Create a project tracking tool")

    results = shared_memory.search_prds("project management", n_results=2)

    assert isinstance(results, list)
    assert len(results) > 0


@pytest.mark.asyncio
async def test_data_schema_validation(test_client, sample_project_brief):
    """Test that all data schemas are properly validated."""
    response = test_client.post(
        "/api/v1/agents/product-owner/run",
        json={"project_brief": sample_project_brief},
    )

    assert response.status_code == 200
    data = response.json()

    assert "run_id" in data
    assert "status" in data
    assert "created_at" in data
    assert "updated_at" in data
    assert "metadata" in data

    if data["prd_artifact"]:
        prd = data["prd_artifact"]

        assert "project_name" in prd
        assert "executive_summary" in prd
        assert "target_audience" in prd
        assert "market_context" in prd
        assert "personas" in prd
        assert "requirements" in prd
        assert "success_metrics" in prd

        for persona in prd["personas"]:
            assert "name" in persona
            assert "description" in persona
            assert "goals" in persona
            assert "pain_points" in persona

        for req in prd["requirements"]:
            assert "id" in req
            assert "title" in req
            assert "description" in req
            assert "priority" in req
            assert "category" in req

        for metric in prd["success_metrics"]:
            assert "name" in metric
            assert "description" in metric
            assert "target" in metric
            assert "measurement_method" in metric


@pytest.mark.asyncio
async def test_orchestrator_agent_interaction(mock_llm_with_json, shared_memory):
    """Test interaction between orchestrator and agent."""
    orchestrator = OrchestratorPipeline(memory=shared_memory)

    assert orchestrator.get_stage_count() == 0

    orchestrator.register_product_owner_stage(llm=mock_llm_with_json)

    assert orchestrator.get_stage_count() == 1
    assert orchestrator.get_stage_names() == ["ProductOwnerAgent"]

    output = await orchestrator.run_product_owner_stage("Test project")

    assert "prd_artifact" in output
    assert "run_id" in output


@pytest.mark.asyncio
async def test_error_propagation(mock_llm_with_json, shared_memory, test_client):
    """Test that errors are properly propagated through the stack."""
    mock_llm_with_json.invoke.side_effect = Exception("Simulated LLM failure")

    response = test_client.post(
        "/api/v1/agents/product-owner/run",
        json={"project_brief": "Test project"},
    )

    assert response.status_code == 500
    assert "detail" in response.json()
