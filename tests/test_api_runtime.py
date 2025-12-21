"""Test API endpoints with core runtime integration."""

import pytest
from fastapi.testclient import TestClient

from metadevdroid.api.app import create_app
from metadevdroid.core import bootstrap_core_runtime, RuntimeConfig


@pytest.fixture
async def test_app():
    """Create test app with runtime."""
    # Create and start runtime
    config = RuntimeConfig(enable_redis=False)
    runtime = await bootstrap_core_runtime(config)
    
    # Create app
    app = create_app()
    app.state.runtime = runtime
    
    # Register test agents
    from metadevdroid.agents.test_agents import TEST_AGENTS
    for agent_id, handler in TEST_AGENTS.items():
        await runtime.orchestrator.register_agent(agent_id, handler)
    
    yield app
    
    # Cleanup
    await runtime.stop()


@pytest.fixture
def client(test_app):
    """Create test client."""
    return TestClient(test_app)


class TestRuntimeEndpoints:
    """Test runtime-specific API endpoints."""

    def test_health_with_runtime(self, client):
        """Test health endpoint with runtime running."""
        response = client.get("/health")
        assert response.status_code == 200
        data = response.json()
        assert "status" in data
        assert "runtime" in data

    def test_runtime_health(self, client):
        """Test runtime health endpoint."""
        response = client.get("/runtime/health")
        assert response.status_code == 200
        data = response.json()
        assert "system_state" in data
        assert "redis_connection" in data
        assert "orchestrator" in data

    def test_runtime_status(self, client):
        """Test runtime status endpoint."""
        response = client.get("/runtime/status")
        assert response.status_code == 200
        data = response.json()
        assert "is_running" in data
        assert "system_state" in data
        assert "orchestrator" in data

    def test_list_agents(self, client):
        """Test listing agents endpoint."""
        response = client.get("/runtime/agents")
        assert response.status_code == 200
        data = response.json()
        assert "agents" in data
        # Should have test agents registered
        agents = data["agents"]
        assert "test_agent" in agents
        assert "hello_agent" in agents

    def test_list_workflows(self, client):
        """Test listing workflows endpoint."""
        response = client.get("/runtime/workflows")
        assert response.status_code == 200
        data = response.json()
        assert "workflows" in data
        assert isinstance(data["workflows"], list)

    def test_create_simple_workflow(self, client):
        """Test creating simple workflow endpoint."""
        workflow_data = {
            "name": "test_workflow",
            "description": "A test workflow",
            "tasks": [
                {
                    "task_id": "echo_task",
                    "agent_id": "test_agent",
                    "parameters": {"action": "echo", "message": "Hello API"}
                }
            ]
        }
        
        response = client.post("/runtime/workflows/simple", json=workflow_data)
        assert response.status_code == 200
        data = response.json()
        assert "workflow_id" in data
        assert "status" in data
        assert data["status"] == "created"

    def test_register_agent(self, client):
        """Test registering agent endpoint."""
        agent_data = {
            "agent_id": "custom_agent",
            "handler_module": "metadevdroid.agents.test_agents",
            "handler_function": "test_agent_handler"
        }
        
        response = client.post("/runtime/agents/register", json=agent_data)
        assert response.status_code == 200
        data = response.json()
        assert data["agent_id"] == "custom_agent"
        assert data["status"] == "registered"

    def test_get_agent_status(self, client):
        """Test getting agent status endpoint."""
        response = client.get("/runtime/agents/test_agent/status")
        assert response.status_code == 200
        data = response.json()
        assert data["agent_id"] == "test_agent"
        assert "status" in data

    def test_get_nonexistent_agent_status(self, client):
        """Test getting status of non-existent agent."""
        response = client.get("/runtime/agents/nonexistent/status")
        assert response.status_code == 404

    def test_list_test_agents(self, client):
        """Test listing test agents endpoint."""
        response = client.get("/runtime/test/agents")
        assert response.status_code == 200
        data = response.json()
        assert "test_agents" in data
        assert "descriptions" in data
        assert "examples" in data
        
        test_agents = data["test_agents"]
        assert "test_agent" in test_agents
        assert "hello_agent" in test_agents

    def test_invalid_workflow_creation(self, client):
        """Test creating workflow with invalid data."""
        # Missing required fields
        invalid_data = {
            "name": "invalid_workflow",
            "tasks": [{"task_id": "test"}]  # Missing agent_id
        }
        
        response = client.post("/runtime/workflows/simple", json=invalid_data)
        assert response.status_code == 400

    def test_workflow_creation_without_runtime(self, client):
        """Test workflow creation when runtime not running."""
        # This test would require a different setup
        # For now, we assume runtime is running in the fixture
        pass


class TestWorkflowExecution:
    """Test workflow execution through API."""

    def test_execute_echo_workflow(self, client):
        """Test executing a simple echo workflow."""
        workflow_data = {
            "name": "echo_workflow",
            "tasks": [
                {
                    "task_id": "echo_1",
                    "agent_id": "test_agent",
                    "parameters": {"action": "echo", "message": "Hello World"}
                }
            ]
        }
        
        # Create workflow
        response = client.post("/runtime/workflows/simple", json=workflow_data)
        assert response.status_code == 200
        workflow_id = response.json()["workflow_id"]
        
        # Wait a bit for execution
        import time
        time.sleep(1)
        
        # Check workflow status
        response = client.get("/runtime/workflows")
        assert response.status_code == 200
        workflows = response.json()["workflows"]
        
        # Find our workflow
        workflow = next((w for w in workflows if w["workflow_id"] == workflow_id), None)
        assert workflow is not None
        assert workflow["name"] == "echo_workflow"

    def test_execute_calculation_workflow(self, client):
        """Test executing a calculation workflow."""
        workflow_data = {
            "name": "calc_workflow",
            "tasks": [
                {
                    "task_id": "calc_1",
                    "agent_id": "test_agent",
                    "parameters": {"action": "calculate", "operation": "add", "a": 10, "b": 5}
                }
            ]
        }
        
        response = client.post("/runtime/workflows/simple", json=workflow_data)
        assert response.status_code == 200
        
        # Wait for execution
        import time
        time.sleep(1)
        
        # Verify workflow was created
        assert response.json()["status"] == "created"

    def test_execute_greeting_workflow(self, client):
        """Test executing a greeting workflow."""
        workflow_data = {
            "name": "greeting_workflow",
            "tasks": [
                {
                    "task_id": "greet_1",
                    "agent_id": "hello_agent",
                    "parameters": {"action": "greet", "name": "Alice", "greeting": "Hi"}
                }
            ]
        }
        
        response = client.post("/runtime/workflows/simple", json=workflow_data)
        assert response.status_code == 200
        
        # Wait for execution
        import time
        time.sleep(1)
        
        assert response.json()["status"] == "created"