"""
Pytest configuration and shared fixtures
"""
import pytest
import asyncio
import tempfile
import os
from typing import AsyncGenerator, Generator
from unittest.mock import Mock, AsyncMock

# Import components to test
from src.orchestrator.core.interfaces import (
    BaseAgent, AgentRegistry, AgentMessage, AgentResponse, 
    AgentStatus, MessageType, WorkflowContext
)
from src.orchestrator.agents import (
    MockLLMAgent, AnalysisAgent, GenerationAgent, 
    ValidationAgent, CoordinatorAgent, AgentFactory
)
from src.orchestrator.sharedmemory import (
    SharedMemoryInterface, SQLiteMemoryStore, PostgreSQLMemoryStore,
    SharedMemoryManager, MemoryEntry
)
from src.orchestrator.orchestrator import (
    Orchestrator, WorkflowManager, WorkflowExecutor,
    WorkflowDefinition, WorkflowStep
)
from src.orchestrator.api.main import app
from src.orchestrator.api.models import *

# Configure pytest-asyncio
pytest_plugins = ("pytest_asyncio",)


@pytest.fixture(scope="session")
def event_loop():
    """Create an instance of the default event loop for the test session."""
    loop = asyncio.get_event_loop_policy().new_event_loop()
    yield loop
    loop.close()


@pytest.fixture
def temp_dir():
    """Create a temporary directory for test files"""
    with tempfile.TemporaryDirectory() as tmp_dir:
        yield tmp_dir


@pytest.fixture
def mock_llm_responses():
    """Mock LLM responses for testing"""
    return {
        "task_data_analysis": {
            "analysis_type": "data_analysis",
            "insights": ["Mock insight 1", "Mock insight 2"],
            "confidence": 0.95,
            "recommendations": ["Mock recommendation 1"]
        },
        "task_sentiment_analysis": {
            "analysis_type": "sentiment_analysis",
            "sentiment": "positive",
            "confidence": 0.88,
            "sentiment_score": 0.76
        },
        "task_text_generation": {
            "generation_type": "text_generation",
            "generated_text": "This is mock generated text.",
            "model_used": "mock-llm-v1",
            "tokens_used": 50
        },
        "task_code_generation": {
            "generation_type": "code_generation", 
            "generated_code": "def mock_function():\n    return 'mock'",
            "language": "python",
            "complexity": "simple"
        },
        "task_data_validation": {
            "validation_type": "data_validation",
            "is_valid": True,
            "validation_score": 0.92,
            "issues": [],
            "suggestions": ["Data format is correct"]
        },
        "request_analysis": {
            "status": "processed",
            "message": "Analysis request processed",
            "data": {"mock": "response"}
        }
    }


@pytest.fixture
async def agent_registry():
    """Create a test agent registry"""
    registry = AgentRegistry()
    yield registry
    # Cleanup is handled by individual agent cleanup


@pytest.fixture
async def mock_agents(agent_registry, mock_llm_responses):
    """Create mock agents for testing"""
    # Create different types of agents
    analysis_agent = AnalysisAgent(
        agent_id="test_analysis",
        config={
            "processing_delay": 0.01,
            "llm_responses": mock_llm_responses
        }
    )
    
    generation_agent = GenerationAgent(
        agent_id="test_generation", 
        config={
            "processing_delay": 0.01,
            "llm_responses": mock_llm_responses
        }
    )
    
    validation_agent = ValidationAgent(
        agent_id="test_validation",
        config={
            "processing_delay": 0.01,
            "llm_responses": mock_llm_responses
        }
    )
    
    coordinator = CoordinatorAgent(agent_id="test_coordinator")
    
    # Register agents
    for agent in [analysis_agent, generation_agent, validation_agent, coordinator]:
        agent_registry.register(agent)
        await agent.initialize()
    
    yield {
        "analysis": analysis_agent,
        "generation": generation_agent,
        "validation": validation_agent,
        "coordinator": coordinator
    }
    
    # Cleanup
    for agent in [analysis_agent, generation_agent, validation_agent, coordinator]:
        await agent.cleanup()


@pytest.fixture
async def sqlite_memory_store(temp_dir):
    """Create a SQLite memory store for testing"""
    db_path = os.path.join(temp_dir, "test_memory.db")
    store = SQLiteMemoryStore(db_path)
    await store.initialize()
    yield store
    # Cleanup is automatic when temp_dir is cleaned up


@pytest.fixture
async def shared_memory_manager(sqlite_memory_store):
    """Create a shared memory manager with SQLite store"""
    manager = SharedMemoryManager()
    manager.register_store("default", sqlite_memory_store)
    manager.register_store("test_store", sqlite_memory_store)
    await manager.initialize_stores()
    yield manager


@pytest.fixture
def sample_workflow():
    """Create a sample workflow for testing"""
    workflow = WorkflowDefinition(
        workflow_id="test_workflow",
        name="Test Workflow",
        description="A test workflow"
    )
    
    # Add steps
    step1 = WorkflowStep("step1", "analysis", "analyze_data")
    step2 = WorkflowStep("step2", "generation", "generate_text")
    step3 = WorkflowStep("step3", "validation", "validate_data")
    
    # Set dependencies
    step2.add_dependency("step1")
    step3.add_dependency("step2")
    
    # Add steps to workflow
    workflow.add_step(step1)
    workflow.add_step(step2) 
    workflow.add_step(step3)
    workflow.set_entry_point("step1")
    
    return workflow


@pytest.fixture
async def orchestrator_instance(agent_registry):
    """Create an orchestrator instance for testing"""
    orchestrator = Orchestrator(agent_registry)
    yield orchestrator
    if orchestrator.is_running:
        await orchestrator.stop()


@pytest.fixture
def mock_websocket_events():
    """Mock WebSocket events for testing"""
    return [
        {
            "type": "agent_status_change",
            "timestamp": "2023-01-01T00:00:00Z",
            "data": {
                "agent_id": "test_agent",
                "old_status": "idle",
                "new_status": "running"
            },
            "source": "orchestrator"
        },
        {
            "type": "workflow_completed",
            "timestamp": "2023-01-01T00:01:00Z", 
            "data": {
                "workflow_id": "test_workflow",
                "execution_id": "test_exec_123",
                "status": "completed",
                "steps_completed": 3
            },
            "source": "orchestrator"
        },
        {
            "type": "memory_store_updated",
            "timestamp": "2023-01-01T00:02:00Z",
            "data": {
                "store_name": "default",
                "key": "test_key",
                "action": "stored"
            },
            "source": "sharedmemory"
        }
    ]


@pytest.fixture
def sample_project_payloads():
    """Sample project payloads for testing"""
    return {
        "data_analysis": {
            "type": "data_analysis",
            "data": {
                "dataset": "sales_data",
                "metrics": ["revenue", "units_sold", "profit_margin"],
                "timeframe": "last_quarter"
            }
        },
        "text_generation": {
            "type": "text_generation",
            "prompt": "Generate a summary of the quarterly sales performance",
            "max_length": 200,
            "tone": "professional"
        },
        "data_validation": {
            "type": "data_validation",
            "data": {
                "sales_data": [100, 150, 200, 175],
                "schema": {
                    "type": "array",
                    "items": {"type": "number"}
                }
            }
        },
        "multi_step_workflow": {
            "workflow_id": "sales_analysis_workflow",
            "name": "Sales Data Analysis Workflow",
            "description": "Analyze sales data and generate report",
            "steps": [
                {
                    "id": "analyze",
                    "agent_type": "analysis",
                    "action": "analyze_data",
                    "dependencies": []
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
            "entry_point": "analyze",
            "initial_data": {
                "dataset": "sales_q4_2023",
                "output_format": "report"
            }
        },
        "api_requests": {
            "create_agent": {
                "agent_type": "analysis",
                "agent_id": "custom_analysis_agent",
                "config": {
                    "processing_delay": 0.1,
                    "custom_setting": "test_value"
                }
            },
            "store_memory": {
                "key": "test_data",
                "value": {"message": "Hello, World!"},
                "namespace": "test_namespace",
                "ttl": 3600,
                "metadata": {"created_by": "test"}
            },
            "retrieve_memory": {
                "key": "test_data",
                "namespace": "test_namespace"
            }
        }
    }


@pytest.fixture
def test_client():
    """Create a test client for FastAPI"""
    from fastapi.testclient import TestClient
    client = TestClient(app)
    return client


@pytest.fixture(autouse=True)
def reset_app_state():
    """Reset global app state before each test"""
    from src.orchestrator.api.main import set_orchestrator_instance, set_shared_memory_instance
    from src.orchestrator.orchestrator import Orchestrator
    from src.orchestrator.sharedmemory import SharedMemoryManager
    from src.orchestrator.core.interfaces import AgentRegistry
    
    # Reset to clean state
    mock_registry = AgentRegistry()
    mock_orchestrator = Orchestrator(mock_registry)
    mock_memory = SharedMemoryManager()
    
    set_orchestrator_instance(mock_orchestrator)
    set_shared_memory_instance(mock_memory)


# Custom markers
def pytest_configure(config):
    """Configure custom pytest markers"""
    config.addinivalue_line("markers", "unit: Unit tests")
    config.addinivalue_line("markers", "integration: Integration tests")
    config.addinivalue_line("markers", "slow: Slow tests")
    config.addinivalue_line("markers", "sqlite: Tests requiring SQLite")
    config.addinivalue_line("markers", "postgres: Tests requiring PostgreSQL")
    config.addinivalue_line("markers", "api: API tests")
    config.addinivalue_line("markers", "websocket: WebSocket tests")


@pytest.fixture
def mock_logger():
    """Mock logger for testing"""
    logger = Mock()
    logger.info = Mock()
    logger.error = Mock()
    logger.warning = Mock()
    logger.debug = Mock()
    return logger


@pytest.fixture
def sample_agent_messages():
    """Sample agent messages for testing"""
    return [
        AgentMessage(
            id="msg_1",
            source_agent="coordinator",
            target_agent="analysis_agent",
            message_type=MessageType.REQUEST,
            payload={"action": "analyze_data", "data": "sample_data"},
            timestamp=1234567890.0
        ),
        AgentMessage(
            id="msg_2", 
            source_agent="analysis_agent",
            target_agent="generation_agent",
            message_type=MessageType.RESPONSE,
            payload={"result": "analysis_complete", "insights": ["insight1"]},
            timestamp=1234567891.0,
            correlation_id="msg_1"
        ),
        AgentMessage(
            id="msg_3",
            source_agent="generation_agent", 
            target_agent=None,
            message_type=MessageType.EVENT,
            payload={"event": "generation_completed", "task_id": "task_123"},
            timestamp=1234567892.0
        )
    ]


# Utility functions for tests
def assert_agent_response_success(response: AgentResponse, expected_data: dict = None):
    """Assert that an agent response indicates success"""
    assert response.success is True
    if expected_data:
        assert response.data is not None
        for key, value in expected_data.items():
            assert key in response.data
            assert response.data[key] == value


def assert_agent_response_failure(response: AgentResponse):
    """Assert that an agent response indicates failure"""
    assert response.success is False
    assert response.error is not None


@pytest.fixture
async def postgres_memory_store():
    """Create a PostgreSQL memory store for testing (requires PostgreSQL)"""
    # This would connect to a test PostgreSQL database
    # For now, return None if PostgreSQL is not available
    try:
        connection_string = "postgresql://test:test@localhost/test_db"
        store = PostgreSQLMemoryStore(connection_string)
        await store.initialize()
        yield store
    except Exception:
        pytest.skip("PostgreSQL not available for testing")
        yield None