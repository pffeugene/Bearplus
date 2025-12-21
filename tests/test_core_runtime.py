"""Tests for core runtime components."""

import pytest
import asyncio
from unittest.mock import AsyncMock, patch

from metadevdroid.core import (
    SystemState,
    Orchestrator,
    CoreRuntime,
    RuntimeConfig,
    SystemStatus,
    AgentStatus,
    WorkflowDefinition,
    WorkflowTask,
    TaskStatus,
    WorkflowStatus,
)
from metadevdroid.agents.test_agents import test_agent_handler


@pytest.fixture
async def system_state():
    """Create a system state instance for testing."""
    state = SystemState(redis_url="redis://localhost:6379", namespace="test:metadevdroid")
    # Mock Redis for testing
    state._redis = AsyncMock()
    yield state
    await state.disconnect()


@pytest.fixture
async def orchestrator(system_state):
    """Create an orchestrator instance for testing."""
    orch = Orchestrator(system_state=system_state)
    await orch.start()
    yield orch
    await orch.stop()


@pytest.fixture
async def core_runtime():
    """Create a core runtime instance for testing."""
    config = RuntimeConfig(enable_redis=False)  # Disable Redis for testing
    runtime = CoreRuntime(config=config)
    await runtime.start()
    yield runtime
    await runtime.stop()


class TestSystemState:
    """Test SystemState functionality."""

    async def test_system_status_operations(self, system_state):
        """Test system status get/set operations."""
        # Test initial status
        status = await system_state.get_system_status()
        assert status == SystemStatus.INITIALIZING

        # Test setting new status
        await system_state.set_system_status(SystemStatus.RUNNING)
        status = await system_state.get_system_status()
        assert status == SystemStatus.RUNNING

    async def test_agent_registration(self, system_state):
        """Test agent registration and status updates."""
        # Register agent
        await system_state.register_agent("test_agent", AgentStatus.IDLE)

        # Check agent status
        status = await system_state.get_agent_status("test_agent")
        assert status == AgentStatus.IDLE

        # Update status
        await system_state.update_agent_status("test_agent", AgentStatus.BUSY)
        status = await system_state.get_agent_status("test_agent")
        assert status == AgentStatus.BUSY

        # Get all agents
        agents = await system_state.get_all_agents()
        assert "test_agent" in agents
        assert agents["test_agent"] == AgentStatus.BUSY

    async def test_context_operations(self, system_state):
        """Test context storage and retrieval."""
        # Set context
        await system_state.set_context("test_key", "test_value")
        await system_state.set_context("number", 42)

        # Get context
        value = await system_state.get_context("test_key")
        assert value == "test_value"

        number = await system_state.get_context("number")
        assert number == 42

        # Get all context
        all_context = await system_state.get_all_context()
        assert "test_key" in all_context
        assert "number" in all_context
        assert all_context["test_key"] == "test_value"
        assert all_context["number"] == 42

        # Clear context
        await system_state.clear_context("test_key")
        value = await system_state.get_context("test_key")
        assert value is None

    async def test_health_check(self, system_state):
        """Test health check functionality."""
        health = await system_state.health_check()
        assert "system_state" in health
        assert "redis_connection" in health
        assert "system_status" in health
        assert "timestamp" in health


class TestOrchestrator:
    """Test Orchestrator functionality."""

    async def test_agent_registration(self, orchestrator):
        """Test agent registration with orchestrator."""
        # Register agent
        await orchestrator.register_agent("test_agent", test_agent_handler)

        # Check agent is registered
        agents = await orchestrator.get_all_agents()
        assert "test_agent" in agents

        # Check agent status
        status = await orchestrator.get_agent_status("test_agent")
        assert status == AgentStatus.IDLE

    async def test_simple_workflow_creation(self, orchestrator):
        """Test simple workflow creation and execution."""
        # Register agent first
        await orchestrator.register_agent("test_agent", test_agent_handler)

        # Create workflow
        workflow_definition = WorkflowDefinition(
            workflow_id="test_workflow",
            name="Test Workflow",
            description="A simple test workflow",
            tasks=[
                WorkflowTask(
                    task_id="echo_task",
                    agent_id="test_agent",
                    action="echo",
                    parameters={"message": "Hello World"},
                )
            ],
        )

        # Create workflow execution
        execution_id = await orchestrator.create_workflow(workflow_definition)
        assert execution_id == "test_workflow"

        # Wait a bit for execution
        await asyncio.sleep(0.5)

        # Check workflow status
        workflow = await orchestrator.get_workflow_status(execution_id)
        assert workflow is not None
        assert workflow.status in [WorkflowStatus.RUNNING, WorkflowStatus.COMPLETED]

    async def test_workflow_with_dependencies(self, orchestrator):
        """Test workflow with task dependencies."""
        # Register agents
        await orchestrator.register_agent("test_agent", test_agent_handler)

        # Create workflow with dependencies
        workflow_definition = WorkflowDefinition(
            workflow_id="dependent_workflow",
            name="Dependent Workflow",
            tasks=[
                WorkflowTask(
                    task_id="task_1",
                    agent_id="test_agent",
                    action="echo",
                    parameters={"message": "First"},
                ),
                WorkflowTask(
                    task_id="task_2",
                    agent_id="test_agent",
                    action="echo",
                    parameters={"message": "Second"},
                ),
            ],
            dependencies={
                "task_2": ["task_1"],  # task_2 depends on task_1
            },
        )

        # Create workflow execution
        execution_id = await orchestrator.create_workflow(workflow_definition)
        assert execution_id == "dependent_workflow"

        # Wait for execution
        await asyncio.sleep(1.0)

        # Check workflow status
        workflow = await orchestrator.get_workflow_status(execution_id)
        assert workflow is not None

    async def test_workflow_cancellation(self, orchestrator):
        """Test workflow cancellation."""
        # Register agent
        await orchestrator.register_agent("test_agent", test_agent_handler)

        # Create workflow with delay
        workflow_definition = WorkflowDefinition(
            workflow_id="cancel_workflow",
            name="Cancel Workflow",
            tasks=[
                WorkflowTask(
                    task_id="delay_task",
                    agent_id="test_agent",
                    action="delay",
                    parameters={"delay": 2.0},
                )
            ],
        )

        # Create and cancel workflow
        execution_id = await orchestrator.create_workflow(workflow_definition)
        cancelled = await orchestrator.cancel_workflow(execution_id)
        assert cancelled is True

        # Check workflow status
        workflow = await orchestrator.get_workflow_status(execution_id)
        assert workflow.status == WorkflowStatus.CANCELLED


class TestCoreRuntime:
    """Test CoreRuntime functionality."""

    async def test_runtime_startup_shutdown(self, core_runtime):
        """Test runtime startup and shutdown."""
        assert core_runtime.is_running is True

        # Check system state
        system_status = await core_runtime.system_state.get_system_status()
        assert system_status == SystemStatus.RUNNING

        # Check orchestrator
        orchestrator_stats = await core_runtime.orchestrator.get_system_stats()
        assert "active_workflows" in orchestrator_stats
        assert "registered_agents" in orchestrator_stats

        # Stop runtime
        await core_runtime.stop()
        assert core_runtime.is_running is False

    async def test_health_check(self, core_runtime):
        """Test runtime health check."""
        health = await core_runtime.health_check()
        
        assert "status" in health
        assert health["status"] == "healthy"
        assert "system_state" in health
        assert "orchestrator" in health
        assert "runtime_config" in health

    async def test_simple_workflow_creation(self, core_runtime):
        """Test simple workflow creation through core runtime."""
        # Create workflow
        execution_id = await core_runtime.create_simple_workflow(
            name="runtime_test",
            tasks=[
                ("task_1", "test_agent", {"action": "echo", "message": "Test"}),
            ],
        )

        assert execution_id is not None

        # Wait for execution
        await asyncio.sleep(0.5)

        # Check workflow exists
        workflow = await core_runtime.orchestrator.get_workflow_status(execution_id)
        assert workflow is not None

    async def test_restart(self, core_runtime):
        """Test runtime restart."""
        # Runtime is already running from fixture
        await core_runtime.restart()
        
        assert core_runtime.is_running is True
        system_status = await core_runtime.system_state.get_system_status()
        assert system_status == SystemStatus.RUNNING


class TestIntegration:
    """Integration tests."""

    async def test_end_to_end_workflow(self, core_runtime):
        """Test complete workflow from creation to completion."""
        # Register test agent
        await core_runtime.orchestrator.register_agent("test_agent", test_agent_handler)

        # Create workflow
        execution_id = await core_runtime.create_simple_workflow(
            name="integration_test",
            tasks=[
                ("echo_task", "test_agent", {"action": "echo", "message": "Integration Test"}),
                ("calculate_task", "test_agent", {"action": "calculate", "operation": "add", "a": 5, "b": 3}),
            ],
        )

        # Wait for completion
        await asyncio.sleep(2.0)

        # Check workflow completed
        workflow = await core_runtime.orchestrator.get_workflow_status(execution_id)
        assert workflow is not None
        assert workflow.status == WorkflowStatus.COMPLETED
        
        # Check results
        assert "echo_task" in workflow.results
        assert "calculate_task" in workflow.results
        
        echo_result = workflow.results["echo_task"]
        assert echo_result["type"] == "echo"
        assert echo_result["input"] == "Integration Test"
        
        calc_result = workflow.results["calculate_task"]
        assert calc_result["type"] == "calculation"
        assert calc_result["result"] == 8