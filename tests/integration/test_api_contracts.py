"""
API contract tests using FastAPI TestClient
"""
import pytest
from fastapi.testclient import TestClient
from unittest.mock import patch, AsyncMock

from src.orchestrator.api.main import app, set_orchestrator_instance, set_shared_memory_instance
from src.orchestrator.api.models import *
from src.orchestrator.orchestrator import Orchestrator
from src.orchestrator.sharedmemory import SharedMemoryManager
from src.orchestrator.core.interfaces import AgentRegistry


class TestAgentAPI:
    """Test agent-related API endpoints"""

    @pytest.fixture
    def test_client(self):
        """Create test client"""
        return TestClient(app)

    @pytest.fixture
    def mock_orchestrator(self):
        """Create mock orchestrator"""
        from src.orchestrator.orchestrator import Orchestrator
        from src.orchestrator.core.interfaces import AgentRegistry
        
        registry = AgentRegistry()
        orchestrator = Orchestrator(registry)
        set_orchestrator_instance(orchestrator)
        return orchestrator

    def test_create_agent_success(self, test_client, mock_orchestrator):
        """Test successful agent creation"""
        response = test_client.post("/agents/", json={
            "agent_type": "analysis",
            "agent_id": "test_analysis_agent",
            "config": {
                "processing_delay": 0.1,
                "custom_setting": "test_value"
            }
        })
        
        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True
        assert data["agent_id"] == "test_analysis_agent"
        assert data["agent_type"] == "analysis"
        assert data["message"] == "Agent test_analysis_agent created successfully"

    def test_create_agent_minimal(self, test_client, mock_orchestrator):
        """Test agent creation with minimal data"""
        response = test_client.post("/agents/", json={
            "agent_type": "mock"
        })
        
        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True
        assert data["agent_type"] == "mock"
        assert data["agent_id"] is not None

    def test_create_agent_invalid_type(self, test_client, mock_orchestrator):
        """Test agent creation with invalid type"""
        response = test_client.post("/agents/", json={
            "agent_type": "invalid_type",
            "agent_id": "test_agent"
        })
        
        assert response.status_code == 500

    def test_list_agents_empty(self, test_client, mock_orchestrator):
        """Test listing agents when none exist"""
        response = test_client.get("/agents/")
        
        assert response.status_code == 200
        data = response.json()
        assert data == []

    def test_list_agents_with_agents(self, test_client, mock_orchestrator):
        """Test listing agents when some exist"""
        # Create some agents first
        test_client.post("/agents/", json={"agent_type": "analysis", "agent_id": "agent1"})
        test_client.post("/agents/", json={"agent_type": "generation", "agent_id": "agent2"})
        
        response = test_client.get("/agents/")
        
        assert response.status_code == 200
        data = response.json()
        assert len(data) == 2
        
        agent_ids = [agent["agent_id"] for agent in data]
        assert "agent1" in agent_ids
        assert "agent2" in agent_ids
        
        for agent in data:
            assert "agent_id" in agent
            assert "status" in agent
            assert "config" in agent

    def test_get_agent_success(self, test_client, mock_orchestrator):
        """Test getting specific agent details"""
        # Create agent first
        test_client.post("/agents/", json={
            "agent_type": "analysis", 
            "agent_id": "specific_agent"
        })
        
        response = test_client.get("/agents/specific_agent")
        
        assert response.status_code == 200
        data = response.json()
        assert data["agent_id"] == "specific_agent"
        assert data["status"] in ["idle", "running", "completed"]

    def test_get_agent_not_found(self, test_client, mock_orchestrator):
        """Test getting nonexistent agent"""
        response = test_client.get("/agents/nonexistent_agent")
        
        assert response.status_code == 404
        assert "Agent not found" in response.json()["detail"]

    def test_delete_agent_success(self, test_client, mock_orchestrator):
        """Test successful agent deletion"""
        # Create agent first
        test_client.post("/agents/", json={"agent_type": "analysis", "agent_id": "delete_me"})
        
        response = test_client.delete("/agents/delete_me")
        
        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True
        assert "Agent delete_me deleted" in data["message"]

    def test_delete_agent_not_found(self, test_client, mock_orchestrator):
        """Test deleting nonexistent agent"""
        response = test_client.delete("/agents/nonexistent")
        
        assert response.status_code == 404
        assert "Agent not found" in response.json()["detail"]


class TestWorkflowAPI:
    """Test workflow-related API endpoints"""

    @pytest.fixture
    def test_client(self):
        """Create test client"""
        return TestClient(app)

    @pytest.fixture
    def mock_orchestrator_with_agents(self):
        """Create mock orchestrator with some agents"""
        from src.orchestrator.orchestrator import Orchestrator
        from src.orchestrator.core.interfaces import AgentRegistry
        
        registry = AgentRegistry()
        orchestrator = Orchestrator(registry)
        
        # Add some agents to the registry
        from src.orchestrator.agents import AgentFactory
        for agent_type in ["analysis", "generation", "validation"]:
            agent = AgentFactory.create_agent(agent_type)
            registry.register(agent)
        
        set_orchestrator_instance(orchestrator)
        return orchestrator

    def test_create_workflow_success(self, test_client, mock_orchestrator_with_agents):
        """Test successful workflow creation"""
        workflow_data = {
            "workflow_id": "test_workflow",
            "name": "Test Workflow",
            "description": "A test workflow",
            "steps": [
                {
                    "id": "analyze",
                    "agent_type": "analysis",
                    "action": "analyze_data"
                },
                {
                    "id": "generate",
                    "agent_type": "generation",
                    "action": "generate_text",
                    "dependencies": ["analyze"]
                }
            ],
            "entry_point": "analyze"
        }
        
        response = test_client.post("/workflows/", json=workflow_data)
        
        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True
        assert data["workflow_id"] == "test_workflow"
        assert "Workflow test_workflow created successfully" in data["message"]

    def test_create_workflow_minimal(self, test_client, mock_orchestrator_with_agents):
        """Test workflow creation with minimal data"""
        workflow_data = {
            "workflow_id": "minimal_workflow",
            "name": "Minimal Workflow",
            "steps": []
        }
        
        response = test_client.post("/workflows/", json=workflow_data)
        
        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True

    def test_execute_workflow_success(self, test_client, mock_orchestrator_with_agents):
        """Test successful workflow execution"""
        # Create workflow first
        workflow_data = {
            "workflow_id": "exec_workflow",
            "name": "Execute Test Workflow",
            "steps": [
                {
                    "id": "analyze",
                    "agent_type": "analysis",
                    "action": "analyze_data"
                }
            ],
            "entry_point": "analyze"
        }
        test_client.post("/workflows/", json=workflow_data)
        
        # Execute workflow
        execute_data = {
            "initial_data": {
                "test_input": "sample data",
                "analysis_type": "comprehensive"
            }
        }
        
        response = test_client.post("/workflows/exec_workflow/execute", json=execute_data)
        
        assert response.status_code == 200
        data = response.json()
        assert "execution_id" in data
        assert "status" in data
        assert "context" in data

    def test_execute_workflow_not_found(self, test_client, mock_orchestrator_with_agents):
        """Test executing nonexistent workflow"""
        execute_data = {"initial_data": {"test": "data"}}
        response = test_client.post("/workflows/nonexistent/execute", json=execute_data)
        
        assert response.status_code == 500  # Internal error for missing workflow

    def test_list_workflows_empty(self, test_client, mock_orchestrator_with_agents):
        """Test listing workflows when none exist"""
        response = test_client.get("/workflows/")
        
        assert response.status_code == 200
        data = response.json()
        assert data["workflows"] == []

    def test_list_workflows_with_workflows(self, test_client, mock_orchestrator_with_agents):
        """Test listing workflows when some exist"""
        # Create some workflows
        workflow1 = {
            "workflow_id": "workflow1",
            "name": "First Workflow",
            "steps": []
        }
        workflow2 = {
            "workflow_id": "workflow2", 
            "name": "Second Workflow",
            "steps": []
        }
        
        test_client.post("/workflows/", json=workflow1)
        test_client.post("/workflows/", json=workflow2)
        
        response = test_client.get("/workflows/")
        
        assert response.status_code == 200
        data = response.json()
        assert len(data["workflows"]) == 2
        assert "workflow1" in data["workflows"]
        assert "workflow2" in data["workflows"]

    def test_get_workflow_success(self, test_client, mock_orchestrator_with_agents):
        """Test getting specific workflow details"""
        # Create workflow first
        workflow_data = {
            "workflow_id": "detail_workflow",
            "name": "Detail Test Workflow",
            "description": "Test workflow for detail endpoint",
            "steps": [
                {
                    "id": "step1",
                    "agent_type": "analysis",
                    "action": "analyze_data"
                }
            ],
            "entry_point": "step1"
        }
        test_client.post("/workflows/", json=workflow_data)
        
        response = test_client.get("/workflows/detail_workflow")
        
        assert response.status_code == 200
        data = response.json()
        assert data["workflow_id"] == "detail_workflow"
        assert data["name"] == "Detail Test Workflow"
        assert data["description"] == "Test workflow for detail endpoint"
        assert "steps" in data
        assert "created_at" in data

    def test_get_workflow_not_found(self, test_client, mock_orchestrator_with_agents):
        """Test getting nonexistent workflow"""
        response = test_client.get("/workflows/nonexistent_workflow")
        
        assert response.status_code == 404
        assert "Workflow not found" in response.json()["detail"]


class TestSharedMemoryAPI:
    """Test SharedMemory-related API endpoints"""

    @pytest.fixture
    def test_client(self):
        """Create test client"""
        return TestClient(app)

    @pytest.fixture
    def mock_shared_memory(self):
        """Create mock shared memory manager"""
        manager = SharedMemoryManager()
        set_shared_memory_instance(manager)
        return manager

    def test_store_memory_success(self, test_client, mock_shared_memory):
        """Test successful memory storage"""
        store_data = {
            "key": "test_key",
            "value": {"message": "Hello, World!", "timestamp": "2023-01-01"},
            "namespace": "test_namespace",
            "ttl": 3600,
            "metadata": {"created_by": "test"}
        }
        
        response = test_client.post("/memory/store", json=store_data)
        
        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True
        assert "entry_id" in data
        assert "Data stored with key test_key" in data["message"]

    def test_store_memory_minimal(self, test_client, mock_shared_memory):
        """Test memory storage with minimal data"""
        store_data = {
            "key": "simple_key",
            "value": "simple_value"
        }
        
        response = test_client.post("/memory/store", json=store_data)
        
        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True

    def test_retrieve_memory_success(self, test_client, mock_shared_memory):
        """Test successful memory retrieval"""
        # Store data first
        store_data = {
            "key": "retrieve_key",
            "value": {"retrievable": "data", "number": 42}
        }
        test_client.post("/memory/store", json=store_data)
        
        # Retrieve data
        retrieve_data = {
            "key": "retrieve_key",
            "namespace": "default"
        }
        
        response = test_client.post("/memory/retrieve", json=retrieve_data)
        
        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True
        assert data["key"] == "retrieve_key"
        assert data["value"]["retrievable"] == "data"
        assert data["value"]["number"] == 42

    def test_retrieve_memory_not_found(self, test_client, mock_shared_memory):
        """Test retrieving nonexistent memory"""
        retrieve_data = {
            "key": "nonexistent_key",
            "namespace": "default"
        }
        
        response = test_client.post("/memory/retrieve", json=retrieve_data)
        
        assert response.status_code == 404
        assert "Key not found" in response.json()["detail"]

    def test_delete_memory_success(self, test_client, mock_shared_memory):
        """Test successful memory deletion"""
        # Store data first
        store_data = {
            "key": "delete_key",
            "value": "will_be_deleted"
        }
        test_client.post("/memory/store", json=store_data)
        
        # Delete data
        response = test_client.delete("/memory/default/delete_key")
        
        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True
        assert "Key delete_key deleted" in data["message"]

    def test_delete_memory_not_found(self, test_client, mock_shared_memory):
        """Test deleting nonexistent memory"""
        response = test_client.delete("/memory/default/nonexistent_key")
        
        assert response.status_code == 200
        data = response.json()
        assert data["success"] is False
        assert "Key not found" in data["message"]

    def test_get_memory_stats_success(self, test_client, mock_shared_memory):
        """Test getting memory statistics"""
        # Store some data first
        for i in range(3):
            test_client.post("/memory/store", json={
                "key": f"stat_key_{i}",
                "value": f"value_{i}",
                "namespace": f"namespace_{i}"
            })
        
        response = test_client.get("/memory/default/stats")
        
        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True
        assert data["store_name"] == "default"
        assert "stats" in data
        assert "total_entries" in data["stats"]


class TestSystemAPI:
    """Test system-related API endpoints"""

    @pytest.fixture
    def test_client(self):
        """Create test client"""
        return TestClient(app)

    @pytest.fixture
    def mock_orchestrator(self):
        """Create mock orchestrator"""
        from src.orchestrator.orchestrator import Orchestrator
        from src.orchestrator.core.interfaces import AgentRegistry
        
        registry = AgentRegistry()
        orchestrator = Orchestrator(registry)
        set_orchestrator_instance(orchestrator)
        return orchestrator

    def test_health_check(self, test_client, mock_orchestrator):
        """Test health check endpoint"""
        response = test_client.get("/health")
        
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "healthy"
        assert "timestamp" in data
        assert data["version"] == "0.1.0"

    def test_status_not_initialized(self, test_client, mock_orchestrator):
        """Test status endpoint when orchestrator is not running"""
        response = test_client.get("/status")
        
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "not_initialized"
        assert data["orchestrator_running"] is False
        assert data["registered_agents"] == 0

    def test_status_running(self, test_client, mock_orchestrator):
        """Test status endpoint when orchestrator is running"""
        # Start the orchestrator
        import asyncio
        asyncio.run(mock_orchestrator.start())
        
        response = test_client.get("/status")
        
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "running"
        assert data["orchestrator_running"] is True

    def test_status_with_agents_and_workflows(self, test_client, mock_orchestrator):
        """Test status with agents and workflows"""
        # Start orchestrator and create some content
        import asyncio
        asyncio.run(mock_orchestrator.start())
        
        # Create some agents
        test_client.post("/agents/", json={"agent_type": "analysis", "agent_id": "agent1"})
        test_client.post("/agents/", json={"agent_type": "generation", "agent_id": "agent2"})
        
        # Create some workflows
        test_client.post("/workflows/", json={
            "workflow_id": "workflow1",
            "name": "Test Workflow 1",
            "steps": []
        })
        
        response = test_client.get("/status")
        
        assert response.status_code == 200
        data = response.json()
        assert data["orchestrator_running"] is True
        assert data["registered_agents"] >= 2
        assert data["workflows_count"] >= 1


class TestWebSocketAPI:
    """Test WebSocket endpoints"""

    @pytest.fixture
    def test_client(self):
        """Create test client"""
        return TestClient(app)

    def test_websocket_connection(self, test_client):
        """Test WebSocket connection establishment"""
        with test_client.websocket_connect("/ws/events") as websocket:
            # Should receive a heartbeat message
            data = websocket.receive_json()
            assert data["type"] == "heartbeat"
            assert "timestamp" in data
            assert data["status"] == "alive"

    def test_websocket_multiple_messages(self, test_client):
        """Test receiving multiple WebSocket messages"""
        with test_client.websocket_connect("/ws/events") as websocket:
            # Should receive multiple heartbeats
            for _ in range(3):
                data = websocket.receive_json()
                assert data["type"] == "heartbeat"
                assert data["status"] == "alive"


class TestAPIErrorHandling:
    """Test API error handling and edge cases"""

    @pytest.fixture
    def test_client(self):
        """Create test client"""
        return TestClient(app)

    def test_invalid_json(self, test_client):
        """Test handling of invalid JSON"""
        response = test_client.post("/agents/", 
            json={},  # Empty JSON should be invalid for agent creation
            headers={"Content-Type": "application/json"}
        )
        
        # Should return validation error or success (depending on implementation)
        assert response.status_code in [200, 422]  # Either valid (with defaults) or validation error

    def test_missing_content_type(self, test_client):
        """Test handling when Content-Type is missing"""
        response = test_client.post("/agents/", 
            data='{"agent_type": "analysis"}',
            headers={"Content-Type": "text/plain"}
        )
        
        # Should handle missing or incorrect content type
        assert response.status_code in [200, 415, 422]

    def test_very_large_payload(self, test_client):
        """Test handling of very large payloads"""
        large_data = {
            "key": "large_key",
            "value": {"data": "x" * 10000},  # 10KB of data
            "namespace": "large_test"
        }
        
        response = test_client.post("/memory/store", json=large_data)
        
        # Should handle large payloads gracefully
        assert response.status_code in [200, 413]  # Success or payload too large

    def test_concurrent_requests(self, test_client):
        """Test handling of concurrent API requests"""
        import concurrent.futures
        import threading
        
        def create_agent(agent_id):
            response = test_client.post("/agents/", json={
                "agent_type": "analysis",
                "agent_id": f"concurrent_agent_{agent_id}"
            })
            return response.status_code == 200
        
        # Run multiple concurrent requests
        with concurrent.futures.ThreadPoolExecutor(max_workers=5) as executor:
            futures = [executor.submit(create_agent, i) for i in range(10)]
            results = [future.result() for future in futures]
        
        # All requests should succeed
        assert all(results)
        
        # Verify all agents were created
        response = test_client.get("/agents/")
        assert response.status_code == 200
        agents = response.json()
        assert len(agents) >= 10

    def test_api_rate_limiting_behavior(self, test_client):
        """Test behavior that might indicate rate limiting"""
        # Make many rapid requests
        responses = []
        for i in range(20):
            response = test_client.get("/health")
            responses.append(response.status_code)
        
        # Should not get rate limited in test environment
        assert all(status == 200 for status in responses)

    def test_cors_headers(self, test_client):
        """Test CORS headers are present"""
        response = test_client.options("/agents/")
        
        # Should have CORS headers
        assert "access-control-allow-origin" in response.headers
        assert "access-control-allow-methods" in response.headers
        assert "access-control-allow-headers" in response.headers


class TestAPIIntegration:
    """Full API integration tests"""

    @pytest.fixture
    def test_client(self):
        """Create test client"""
        return TestClient(app)

    @pytest.fixture
    def initialized_system(self, test_client):
        """Initialize system with agents and workflows"""
        from src.orchestrator.orchestrator import Orchestrator
        from src.orchestrator.core.interfaces import AgentRegistry
        from src.orchestrator.sharedmemory import SharedMemoryManager
        
        # Set up orchestrator
        registry = AgentRegistry()
        orchestrator = Orchestrator(registry)
        set_orchestrator_instance(orchestrator)
        
        # Set up shared memory
        memory_manager = SharedMemoryManager()
        set_shared_memory_instance(memory_manager)
        
        return {
            "orchestrator": orchestrator,
            "memory_manager": memory_manager
        }

    @pytest.mark.asyncio
    def test_full_workflow_lifecycle(self, test_client, initialized_system):
        """Test complete workflow lifecycle through API"""
        # 1. Create agents
        agents_to_create = [
            {"agent_type": "analysis", "agent_id": "api_analysis"},
            {"agent_type": "generation", "agent_id": "api_generation"},
            {"agent_type": "validation", "agent_id": "api_validation"}
        ]
        
        for agent_data in agents_to_create:
            response = test_client.post("/agents/", json=agent_data)
            assert response.status_code == 200
        
        # 2. Verify agents were created
        response = test_client.get("/agents/")
        assert response.status_code == 200
        agents = response.json()
        assert len(agents) >= 3
        
        # 3. Create workflow
        workflow_data = {
            "workflow_id": "lifecycle_workflow",
            "name": "Full Lifecycle Workflow",
            "description": "Complete API workflow test",
            "steps": [
                {
                    "id": "analyze",
                    "agent_type": "analysis",
                    "action": "analyze_data"
                },
                {
                    "id": "generate",
                    "agent_type": "generation", 
                    "action": "generate_text",
                    "dependencies": ["analyze"]
                },
                {
                    "id": "validate",
                    "agent_type": "validation",
                    "action": "validate_data",
                    "dependencies": ["generate"]
                }
            ],
            "entry_point": "analyze"
        }
        
        response = test_client.post("/workflows/", json=workflow_data)
        assert response.status_code == 200
        
        # 4. Execute workflow
        execute_data = {
            "initial_data": {
                "input_text": "API integration test data",
                "analysis_type": "comprehensive",
                "output_requirements": "professional summary"
            }
        }
        
        response = test_client.post("/workflows/lifecycle_workflow/execute", json=execute_data)
        assert response.status_code == 200
        execution_result = response.json()
        assert execution_result["status"] in ["completed", "failed"]
        
        # 5. Store some memory data
        memory_data = {
            "key": "workflow_result",
            "value": execution_result,
            "namespace": "api_test",
            "metadata": {"workflow_id": "lifecycle_workflow"}
        }
        
        response = test_client.post("/memory/store", json=memory_data)
        assert response.status_code == 200
        
        # 6. Retrieve memory data
        retrieve_data = {
            "key": "workflow_result",
            "namespace": "api_test"
        }
        
        response = test_client.post("/memory/retrieve", json=retrieve_data)
        assert response.status_code == 200
        retrieved_data = response.json()
        assert retrieved_data["value"]["execution_id"] == execution_result["execution_id"]
        
        # 7. Check system status
        response = test_client.get("/status")
        assert response.status_code == 200
        status = response.json()
        assert status["registered_agents"] >= 3
        assert status["workflows_count"] >= 1

    def test_memory_and_workflow_integration(self, test_client, initialized_system):
        """Test integration between memory and workflow systems"""
        # 1. Store initial data in memory
        initial_data = {
            "key": "initial_dataset",
            "value": {
                "records": [{"id": 1, "value": 100}, {"id": 2, "value": 200}],
                "analysis_requirements": ["summary", "trends"]
            },
            "namespace": "workflow_data"
        }
        
        test_client.post("/memory/store", json=initial_data)
        
        # 2. Create workflow that will use this data
        workflow_data = {
            "workflow_id": "data_analysis_workflow",
            "name": "Data Analysis Workflow",
            "steps": [
                {
                    "id": "analyze",
                    "agent_type": "analysis",
                    "action": "analyze_data"
                }
            ],
            "entry_point": "analyze"
        }
        
        test_client.post("/workflows/", json=workflow_data)
        
        # 3. Execute workflow (it would ideally retrieve the memory data)
        execute_data = {
            "initial_data": {
                "source": "workflow_data:initial_dataset",
                "analysis_type": "statistical"
            }
        }
        
        response = test_client.post("/workflows/data_analysis_workflow/execute", json=execute_data)
        assert response.status_code == 200
        
        # 4. Verify both systems are working
        response = test_client.get("/memory/default/stats")
        assert response.status_code == 200
        
        response = test_client.get("/workflows/")
        assert response.status_code == 200