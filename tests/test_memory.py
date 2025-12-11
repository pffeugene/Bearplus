"""Tests for SharedMemory."""

import pytest

from metadevdroid.models.schemas import AgentRunStatus, Persona, PRDArtifact, Requirement, SuccessMetric


def test_shared_memory_initialization(temp_db, temp_chroma_dir):
    """Test SharedMemory initialization."""
    from metadevdroid.memory.shared_memory import SharedMemory

    memory = SharedMemory(db_path=temp_db, chroma_path=temp_chroma_dir)

    assert memory.db_path == temp_db
    assert memory.chroma_path == temp_chroma_dir


def test_create_run(shared_memory):
    """Test creating a new run."""
    run_id = shared_memory.create_run(agent_type="test_agent", metadata={"key": "value"})

    assert run_id is not None
    assert isinstance(run_id, str)


def test_update_run_status(shared_memory):
    """Test updating run status."""
    run_id = shared_memory.create_run(agent_type="test_agent")

    shared_memory.update_run_status(run_id, AgentRunStatus.RUNNING)
    run = shared_memory.get_run(run_id)
    assert run.status == AgentRunStatus.RUNNING

    shared_memory.update_run_status(run_id, AgentRunStatus.COMPLETED)
    run = shared_memory.get_run(run_id)
    assert run.status == AgentRunStatus.COMPLETED


def test_update_run_status_with_error(shared_memory):
    """Test updating run status with error message."""
    run_id = shared_memory.create_run(agent_type="test_agent")

    error_msg = "Test error message"
    shared_memory.update_run_status(run_id, AgentRunStatus.FAILED, error_message=error_msg)

    run = shared_memory.get_run(run_id)
    assert run.status == AgentRunStatus.FAILED
    assert run.error_message == error_msg


def test_store_and_retrieve_prd_artifact(shared_memory):
    """Test storing and retrieving PRD artifact."""
    run_id = shared_memory.create_run(agent_type="product_owner")

    prd = PRDArtifact(
        project_name="Test Project",
        executive_summary="This is a test project",
        target_audience="Software developers",
        market_context="Growing market",
        personas=[
            Persona(
                name="Developer Dave",
                description="A software developer",
                goals=["Write clean code", "Ship fast"],
                pain_points=["Unclear requirements", "Technical debt"],
                characteristics={"experience": "senior"},
            )
        ],
        requirements=[
            Requirement(
                id="REQ-001",
                title="User Authentication",
                description="Implement secure authentication",
                priority="high",
                category="functional",
            )
        ],
        success_metrics=[
            SuccessMetric(
                name="User Adoption",
                description="Number of active users",
                target="1000 MAU",
                measurement_method="Analytics tracking",
            )
        ],
        technical_constraints="Must support mobile",
        competitive_analysis="No direct competitors",
    )

    shared_memory.store_prd_artifact(run_id, prd)

    retrieved_run = shared_memory.get_run(run_id)
    assert retrieved_run is not None
    assert retrieved_run.prd_artifact is not None

    retrieved_prd = retrieved_run.prd_artifact
    assert retrieved_prd.project_name == "Test Project"
    assert len(retrieved_prd.personas) == 1
    assert len(retrieved_prd.requirements) == 1
    assert len(retrieved_prd.success_metrics) == 1


def test_get_run_not_found(shared_memory):
    """Test getting a non-existent run."""
    run = shared_memory.get_run("nonexistent-id")
    assert run is None


def test_list_runs(shared_memory):
    """Test listing runs."""
    for i in range(5):
        shared_memory.create_run(agent_type="test_agent", metadata={"index": i})

    runs = shared_memory.list_runs()
    assert len(runs) >= 5


def test_list_runs_by_agent_type(shared_memory):
    """Test listing runs filtered by agent type."""
    shared_memory.create_run(agent_type="product_owner")
    shared_memory.create_run(agent_type="product_owner")
    shared_memory.create_run(agent_type="other_agent")

    runs = shared_memory.list_runs(agent_type="product_owner")
    assert len(runs) >= 2


def test_list_runs_with_limit(shared_memory):
    """Test listing runs with limit."""
    for i in range(10):
        shared_memory.create_run(agent_type="test_agent")

    runs = shared_memory.list_runs(limit=5)
    assert len(runs) == 5


def test_search_prds(shared_memory):
    """Test searching PRD artifacts."""
    run_id = shared_memory.create_run(agent_type="product_owner")

    prd = PRDArtifact(
        project_name="Task Management System",
        executive_summary="A comprehensive task management solution for teams",
        target_audience="Remote teams",
        market_context="High demand for collaboration tools",
        personas=[],
        requirements=[],
        success_metrics=[],
    )

    shared_memory.store_prd_artifact(run_id, prd)

    results = shared_memory.search_prds("task management", n_results=5)

    assert isinstance(results, list)


def test_metadata_persistence(shared_memory):
    """Test that metadata is properly persisted."""
    metadata = {"user_id": "user-123", "priority": "high", "tags": ["urgent", "client"]}
    run_id = shared_memory.create_run(agent_type="test_agent", metadata=metadata)

    run = shared_memory.get_run(run_id)
    assert run.metadata["user_id"] == "user-123"
    assert run.metadata["priority"] == "high"
    assert "urgent" in run.metadata["tags"]


def test_concurrent_runs(shared_memory):
    """Test handling multiple concurrent runs."""
    run_ids = []
    for i in range(3):
        run_id = shared_memory.create_run(agent_type=f"agent_{i}")
        run_ids.append(run_id)

    for run_id in run_ids:
        run = shared_memory.get_run(run_id)
        assert run is not None
        assert run.status == AgentRunStatus.PENDING


def test_prd_artifact_update(shared_memory):
    """Test updating an existing PRD artifact."""
    run_id = shared_memory.create_run(agent_type="product_owner")

    prd1 = PRDArtifact(
        project_name="Initial Project",
        executive_summary="First version",
        target_audience="Users",
        market_context="Market v1",
        personas=[],
        requirements=[],
        success_metrics=[],
    )
    shared_memory.store_prd_artifact(run_id, prd1)

    prd2 = PRDArtifact(
        project_name="Updated Project",
        executive_summary="Second version",
        target_audience="Updated users",
        market_context="Market v2",
        personas=[],
        requirements=[],
        success_metrics=[],
    )
    shared_memory.store_prd_artifact(run_id, prd2)

    run = shared_memory.get_run(run_id)
    assert run.prd_artifact.project_name == "Updated Project"
    assert run.prd_artifact.executive_summary == "Second version"
