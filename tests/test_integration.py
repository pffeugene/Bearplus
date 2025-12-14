"""
Integration tests for MetaDevDroid system.
"""

import unittest
from unittest.mock import Mock, patch, AsyncMock
import asyncio
import tempfile
import json
from datetime import datetime

import httpx
from fastapi.testclient import TestClient

from src.metadevdroid.api import create_app
from src.metadevdroid.orchestrator import Orchestrator
from src.metadevdroid.memory import SharedMemory
from src.metadevdroid.models import (
    EngineerRequest, ArchitectOutput, DependencyManifest, LanguageType, TaskStatus
)


class TestOrchestratorIntegration(unittest.TestCase):
    """Integration tests for Orchestrator with mocked components."""
    
    def setUp(self):
        """Set up test fixtures."""
        # Create temporary directory for test data
        self.test_dir = tempfile.mkdtemp()
        
        # Create mock memory
        self.mock_memory = Mock(spec=SharedMemory)
        self.mock_memory.store_blueprint.return_value = True
        self.mock_memory.get_recent_blueprints.return_value = []
        
        # Create mock LLM client
        self.mock_llm_client = Mock()
        
        # Create orchestrator with mocks
        self.orchestrator = Orchestrator(self.mock_memory, self.mock_llm_client)
    
    def tearDown(self):
        """Clean up test fixtures."""
        import shutil
        shutil.rmtree(self.test_dir, ignore_errors=True)
    
    def test_orchestrator_initialization(self):
        """Test orchestrator initializes correctly with all agents."""
        status = self.orchestrator.get_agent_status()
        
        self.assertIn("orchestrator", status)
        self.assertIn("agents", status)
        self.assertIn("engineer", status["agents"])
        
        engineer_status = status["agents"]["engineer"]
        self.assertTrue(engineer_status["available"])
        self.assertEqual(engineer_status["type"], "EngineerAgent")
        self.assertIn(LanguageType.KOTLIN, engineer_status["capabilities"])
        self.assertIn(LanguageType.JAVA, engineer_status["capabilities"])
    
    def test_get_memory_stats(self):
        """Test memory statistics retrieval."""
        stats = self.orchestrator.get_memory_stats()
        
        self.assertIn("recent_blueprints_count", stats)
        self.assertIn("db_path", stats)
        self.assertIn("chroma_path", stats)
        
        # Verify path strings
        self.assertIsInstance(stats["db_path"], str)
        self.assertIsInstance(stats["chroma_path"], str)
    
    @patch('asyncio.run')
    def test_submit_engineer_task_success(self, mock_run):
        """Test successful engineer task submission."""
        # Mock the async execution
        mock_run.return_value = Mock(
            status=TaskStatus.COMPLETED,
            task_id="test-123",
            code_patches=[],
            dependency_manifests=[],
            diff_summary="Test summary",
            error_message=None,
            execution_time=1.5
        )
        
        # Create request
        request = EngineerRequest(
            task_id="test-123",
            operations=["generate"],
            language_focus=LanguageType.KOTLIN,
            architect_output=ArchitectOutput(
                module_specification={"package": "com.test", "class_name": "Test"},
                dependencies_needed=[],
                code_structure={}
            )
        )
        
        # Submit task
        response = self.orchestrator.submit_engineer_task(request)
        
        # Verify response
        self.assertEqual(response.task_id, "test-123")
        self.assertEqual(response.status, TaskStatus.COMPLETED)
        self.assertIsNotNone(response.execution_time)
    
    @patch('asyncio.run')
    def test_submit_engineer_task_failure(self, mock_run):
        """Test engineer task submission failure."""
        # Mock failed execution
        mock_run.return_value = Mock(
            status=TaskStatus.FAILED,
            task_id="test-456",
            error_message="Test error"
        )
        
        request = EngineerRequest(
            task_id="test-456",
            operations=["generate"]
        )
        
        response = self.orchestrator.submit_engineer_task(request)
        
        self.assertEqual(response.status, TaskStatus.FAILED)
        self.assertIn("Test error", response.error_message)
    
    def test_submit_engineer_task_no_agent(self):
        """Test engineer task submission without available agent."""
        # Temporarily remove agent
        original_engine = self.orchestrator.workflow_engines.get("engineer")
        self.orchestrator.workflow_engines["engineer"] = None
        
        try:
            request = EngineerRequest(
                task_id="test-789",
                operations=["generate"]
            )
            
            response = self.orchestrator.submit_engineer_task(request)
            
            self.assertEqual(response.status, TaskStatus.FAILED)
            self.assertIn("Engineer agent not available", response.error_message)
        
        finally:
            # Restore agent
            if original_engine:
                self.orchestrator.workflow_engines["engineer"] = original_engine


class TestAPIEndpoints(unittest.TestCase):
    """Integration tests for FastAPI endpoints."""
    
    def setUp(self):
        """Set up test fixtures."""
        # Create app with mocked dependencies
        self.app = create_app(memory=Mock(), llm_client=Mock())
        self.client = TestClient(self.app)
        
        # Mock the orchestrator
        with patch('src.metadevdroid.api.orchestrator') as mock_orchestrator:
            self.mock_orchestrator = Mock()
            self.mock_orchestrator.get_agent_status.return_value = {
                "orchestrator": {"status": "running"},
                "agents": {"engineer": {"available": True}}
            }
            self.mock_orchestrator.get_memory_stats.return_value = {
                "recent_blueprints_count": 0
            }
            mock_orchestrator.return_value = self.mock_orchestrator
    
    def test_submit_build_request(self):
        """Test POST /agents/engineer/build endpoint."""
        request_data = {
            "target_module": "test_module",
            "language_focus": "kotlin",
            "safe_mode": True,
            "operations": ["generate"],
            "configuration": {}
        }
        
        response = self.client.post("/agents/engineer/build", json=request_data)
        
        self.assertEqual(response.status_code, 200)
        
        data = response.json()
        self.assertIn("task_id", data)
        self.assertIn("status", data)
        self.assertEqual(data["status"], "pending")
        
        # Verify UUID format
        import uuid
        try:
            uuid.UUID(data["task_id"])
        except ValueError:
            self.fail("task_id is not a valid UUID")
    
    def test_submit_build_request_with_architect_output(self):
        """Test build request with architect output."""
        request_data = {
            "target_module": "android_app",
            "language_focus": "kotlin",
            "architect_output": {
                "module_specification": {
                    "package": "com.example.app",
                    "class_name": "MainActivity"
                },
                "dependencies_needed": [
                    {
                        "group_id": "androidx.compose",
                        "artifact_id": "compose-ui",
                        "version": "1.5.0"
                    }
                ],
                "code_structure": {},
                "design_patterns": ["MVVM"],
                "architecture_decisions": ["Use Compose UI"]
            }
        }
        
        response = self.client.post("/agents/engineer/build", json=request_data)
        
        self.assertEqual(response.status_code, 200)
        
        data = response.json()
        self.assertIn("task_id", data)
        self.assertEqual(data["status"], "pending")
    
    def test_get_build_status(self):
        """Test GET /agents/engineer/build/{task_id}/status endpoint."""
        # First submit a build request
        request_data = {
            "target_module": "test_module",
            "language_focus": "kotlin"
        }
        submit_response = self.client.post("/agents/engineer/build", json=request_data)
        task_id = submit_response.json()["task_id"]
        
        # Get status
        status_response = self.client.get(f"/agents/engineer/build/{task_id}/status")
        
        self.assertEqual(status_response.status_code, 200)
        
        status_data = status_response.json()
        self.assertEqual(status_data["task_id"], task_id)
        self.assertIn("status", status_data)
        self.assertIn("progress", status_data)
        self.assertIn("message", status_data)
        self.assertIn("created_at", status_data)
    
    def test_get_build_status_not_found(self):
        """Test GET status for non-existent task."""
        response = self.client.get("/agents/engineer/build/non-existent-id/status")
        self.assertEqual(response.status_code, 404)
    
    def test_get_build_result(self):
        """Test GET /agents/engineer/build/{task_id} endpoint."""
        # Submit and get task ID
        request_data = {
            "target_module": "test_module",
            "language_focus": "kotlin"
        }
        submit_response = self.client.post("/agents/engineer/build", json=request_data)
        task_id = submit_response.json()["task_id"]
        
        # Get result
        result_response = self.client.get(f"/agents/engineer/build/{task_id}")
        
        self.assertEqual(result_response.status_code, 200)
        
        result_data = result_response.json()
        self.assertEqual(result_data["task_id"], task_id)
        self.assertIn("status", result_data)
        self.assertIn("code_patches", result_data)
        self.assertIn("dependency_manifests", result_data)
    
    def test_get_agent_capabilities(self):
        """Test GET /agents/engineer/capabilities endpoint."""
        response = self.client.get("/agents/engineer/capabilities")
        
        self.assertEqual(response.status_code, 200)
        
        capabilities = response.json()
        
        # Verify expected structure
        self.assertIn("supported_languages", capabilities)
        self.assertIn("supported_operations", capabilities)
        self.assertIn("safe_mode_features", capabilities)
        self.assertIn("configuration_options", capabilities)
        self.assertIn("gradle_features", capabilities)
        
        # Verify language support
        self.assertIn("kotlin", capabilities["supported_languages"])
        self.assertIn("java", capabilities["supported_languages"])
    
    def test_get_code_templates(self):
        """Test GET /agents/engineer/templates endpoint."""
        response = self.client.get("/agents/engineer/templates")
        
        self.assertEqual(response.status_code, 200)
        
        templates = response.json()
        
        # Verify template categories
        self.assertIn("kotlin_templates", templates)
        self.assertIn("java_templates", templates)
        self.assertIn("gradle_templates", templates)
        
        # Verify some expected templates
        self.assertIn("android_activity", templates["kotlin_templates"])
        self.assertIn("mvvm_viewmodel", templates["kotlin_templates"])
        self.assertIn("spring_controller", templates["java_templates"])
    
    def test_get_orchestrator_status(self):
        """Test GET /orchestrator/status endpoint."""
        response = self.client.get("/orchestrator/status")
        
        self.assertEqual(response.status_code, 200)
        
        status = response.json()
        
        # Verify structure
        self.assertIn("orchestrator", status)
        self.assertIn("agents", status)
        self.assertIn("memory", status)
        
        # Verify orchestrator status
        orchestrator_status = status["orchestrator"]
        self.assertEqual(orchestrator_status["status"], "running")
        
        # Verify agents
        agents = status["agents"]
        self.assertIn("engineer", agents)
    
    def test_api_error_handling(self):
        """Test API error handling for invalid requests."""
        # Test invalid JSON
        response = self.client.post("/agents/engineer/build", 
                                  json={"invalid": "request"})
        
        self.assertEqual(response.status_code, 422)  # Validation error
        
        # Test missing required fields
        response = self.client.post("/agents/engineer/build", json={})
        self.assertEqual(response.status_code, 422)
    
    def test_cors_headers(self):
        """Test CORS headers are properly set."""
        response = self.client.options("/agents/engineer/build")
        
        self.assertIn("access-control-allow-origin", response.headers)
        self.assertIn("access-control-allow-methods", response.headers)
        self.assertIn("access-control-allow-headers", response.headers)


class TestMemorySystemIntegration(unittest.TestCase):
    """Integration tests for memory system interactions."""
    
    def setUp(self):
        """Set up test fixtures."""
        self.test_dir = tempfile.mkdtemp()
        self.memory = SharedMemory(f"{self.test_dir}/test.db", f"{self.test_dir}/chroma")
    
    def tearDown(self):
        """Clean up test fixtures."""
        import shutil
        shutil.rmtree(self.test_dir, ignore_errors=True)
    
    def test_blueprint_storage_and_retrieval(self):
        """Test storing and retrieving code blueprints."""
        from src.metadevdroid.models import CodeBlueprint, LanguageType
        
        # Create test blueprint
        blueprint = CodeBlueprint(
            name="TestModule",
            description="Test module for integration",
            language=LanguageType.KOTLIN,
            source_code="class TestClass { fun test() = Unit }",
            dependencies=["org.jetbrains.kotlin:kotlin-stdlib:1.9.0"]
        )
        
        # Store blueprint
        result = self.memory.store_blueprint(blueprint)
        self.assertTrue(result)
        
        # Retrieve blueprint
        retrieved = self.memory.get_blueprint(blueprint.id)
        self.assertIsNotNone(retrieved)
        self.assertEqual(retrieved.name, "TestModule")
        self.assertEqual(retrieved.language, LanguageType.KOTLIN)
        self.assertEqual(retrieved.source_code, "class TestClass { fun test() = Unit }")
    
    def test_code_chunk_storage(self):
        """Test storage of code chunks as embeddings."""
        from src.metadevdroid.models import CodeBlueprint, LanguageType
        
        # Create blueprint with substantial code
        code = """
class MainActivity {
    private fun setupUI() {
        println("Setting up UI")
    }
    
    private fun loadData() {
        println("Loading data")
    }
}
"""
        
        blueprint = CodeBlueprint(
            name="AndroidActivity",
            description="Android activity module",
            language=LanguageType.KOTLIN,
            source_code=code
        )
        
        # Store blueprint (should also store embeddings)
        result = self.memory.store_blueprint(blueprint)
        self.assertTrue(result)
        
        # Search code chunks
        results = self.memory.search_code_chunks(
            "setup UI", 
            LanguageType.KOTLIN, 
            limit=5
        )
        
        # Should find relevant chunks
        self.assertGreater(len(results), 0)
        
        # Check structure of results
        for result in results:
            self.assertIn("document", result)
            self.assertIn("metadata", result)
            self.assertIn("distance", result)
    
    def test_recent_blueprints_retrieval(self):
        """Test retrieval of recent blueprints."""
        from src.metadevdroid.models import CodeBlueprint, LanguageType
        
        # Create multiple blueprints
        blueprints = []
        for i in range(5):
            blueprint = CodeBlueprint(
                name=f"TestModule{i}",
                language=LanguageType.KOTLIN,
                source_code=f"class TestClass{i}"
            )
            blueprints.append(blueprint)
            self.memory.store_blueprint(blueprint)
        
        # Get recent blueprints
        recent = self.memory.get_recent_blueprints(3)
        
        # Should return most recent 3
        self.assertEqual(len(recent), 3)
        
        # Should be in reverse chronological order
        self.assertEqual(recent[0].name, "TestModule4")
        self.assertEqual(recent[1].name, "TestModule3")
        self.assertEqual(recent[2].name, "TestModule2")


class TestLangGraphWorkflowIntegration(unittest.TestCase):
    """Integration tests for LangGraph workflow."""
    
    def setUp(self):
        """Set up test fixtures."""
        self.mock_memory = Mock(spec=SharedMemory)
        self.mock_memory.store_blueprint.return_value = True
        
        # Create engineer agent with mock memory
        from src.metadevdroid.agents.engineer import EngineerAgent
        self.engineer = EngineerAgent(self.mock_memory)
    
    def test_langgraph_workflow_creation(self):
        """Test LangGraph workflow can be created."""
        from src.metadevdroid.langgraph import LangGraphEngineer
        
        langgraph_engineer = LangGraphEngineer(self.engineer)
        
        self.assertIsNotNone(langgraph_engineer.graph)
        self.assertEqual(langgraph_engineer.engineer_agent, self.engineer)
    
    @patch('asyncio.run')
    def test_workflow_execution_success(self, mock_run):
        """Test successful workflow execution."""
        from src.metadevdroid.langgraph import LangGraphEngineer
        
        # Mock successful execution
        mock_run.return_value = Mock(
            status=TaskStatus.COMPLETED,
            task_id="workflow-123",
            code_patches=[],
            dependency_manifests=[],
            diff_summary="Workflow completed",
            error_message=None
        )
        
        langgraph_engineer = LangGraphEngineer(self.engineer)
        
        request = EngineerRequest(
            task_id="workflow-123",
            operations=["generate"],
            architect_output=ArchitectOutput(
                module_specification={"test": "spec"},
                dependencies_needed=[],
                code_structure={}
            )
        )
        
        response = langgraph_engineer.execute_workflow(request)
        
        self.assertEqual(response.status, TaskStatus.COMPLETED)
        self.assertEqual(response.task_id, "workflow-123")
    
    def test_workflow_state_management(self):
        """Test workflow state transitions."""
        from src.metadevdroid.langgraph import LangGraphEngineer, EngineerState
        
        langgraph_engineer = LangGraphEngineer(self.engineer)
        
        # Create initial state
        initial_state = EngineerState(
            request=EngineerRequest(
                task_id="test-workflow",
                operations=["generate"]
            ),
            architect_output=None,
            code_patches=[],
            dependency_manifests=[],
            diff_summary="",
            status=TaskStatus.PENDING,
            error_message=None,
            current_step="validate_input",
            messages=[]
        )
        
        # Test validation step
        validated_state = langgraph_engineer._validate_input(initial_state)
        
        self.assertIn("messages", validated_state)
        self.assertGreater(len(validated_state["messages"]), 0)


if __name__ == '__main__':
    unittest.main()