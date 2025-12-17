"""
Unit tests for core interfaces and base classes
"""
import pytest
from datetime import datetime
from unittest.mock import Mock

from src.orchestrator.core.interfaces import (
    BaseAgent, AgentRegistry, AgentMessage, AgentResponse, 
    AgentStatus, MessageType, WorkflowContext
)


class TestAgentStatus:
    """Test AgentStatus enum"""

    def test_agent_status_values(self):
        """Test all agent status values"""
        assert AgentStatus.IDLE.value == "idle"
        assert AgentStatus.RUNNING.value == "running"
        assert AgentStatus.COMPLETED.value == "completed"
        assert AgentStatus.FAILED.value == "failed"
        assert AgentStatus.TIMEOUT.value == "timeout"


class TestMessageType:
    """Test MessageType enum"""

    def test_message_type_values(self):
        """Test all message type values"""
        assert MessageType.REQUEST.value == "request"
        assert MessageType.RESPONSE.value == "response"
        assert MessageType.EVENT.value == "event"
        assert MessageType.ERROR.value == "error"


class TestAgentMessage:
    """Test AgentMessage dataclass"""

    def test_agent_message_creation(self):
        """Test creating an AgentMessage"""
        message = AgentMessage(
            id="test_msg_1",
            source_agent="agent_a",
            target_agent="agent_b",
            message_type=MessageType.REQUEST,
            payload={"action": "test_action"},
            timestamp=1234567890.0,
            correlation_id="corr_123"
        )
        
        assert message.id == "test_msg_1"
        assert message.source_agent == "agent_a"
        assert message.target_agent == "agent_b"
        assert message.message_type == MessageType.REQUEST
        assert message.payload == {"action": "test_action"}
        assert message.timestamp == 1234567890.0
        assert message.correlation_id == "corr_123"

    def test_agent_message_minimal(self):
        """Test creating minimal AgentMessage"""
        message = AgentMessage(
            id="test_msg_2",
            source_agent="agent_a",
            target_agent=None,
            message_type=MessageType.EVENT,
            payload={"event": "test_event"},
            timestamp=1234567891.0
        )
        
        assert message.correlation_id is None


class TestAgentResponse:
    """Test AgentResponse dataclass"""

    def test_agent_response_success(self):
        """Test successful AgentResponse"""
        response = AgentResponse(
            success=True,
            data={"result": "success_data"},
            execution_time=1.5
        )
        
        assert response.success is True
        assert response.data == {"result": "success_data"}
        assert response.error is None
        assert response.execution_time == 1.5

    def test_agent_response_failure(self):
        """Test failed AgentResponse"""
        response = AgentResponse(
            success=False,
            error="Test error message"
        )
        
        assert response.success is False
        assert response.data is None
        assert response.error == "Test error message"
        assert response.execution_time is None


class TestWorkflowContext:
    """Test WorkflowContext class"""

    def test_workflow_context_creation(self):
        """Test creating WorkflowContext"""
        context = WorkflowContext("test_workflow_123")
        
        assert context.workflow_id == "test_workflow_123"
        assert context.data == {}
        assert context.metadata == {}
        assert context.start_time is None
        assert context.end_time is None

    def test_workflow_context_auto_id(self):
        """Test WorkflowContext with auto-generated ID"""
        context = WorkflowContext()
        
        assert context.workflow_id is not None
        assert len(context.workflow_id) > 0

    def test_set_get_data(self):
        """Test setting and getting workflow data"""
        context = WorkflowContext()
        
        context.set_data("key1", "value1")
        context.set_data("key2", {"nested": "data"})
        
        assert context.get_data("key1") == "value1"
        assert context.get_data("key2") == {"nested": "data"}
        assert context.get_data("nonexistent") is None
        assert context.get_data("nonexistent", "default") == "default"

    def test_set_get_metadata(self):
        """Test setting and getting workflow metadata"""
        context = WorkflowContext()
        
        context.set_metadata("priority", "high")
        context.set_metadata("tags", ["urgent", "important"])
        
        assert context.get_metadata("priority") == "high"
        assert context.get_metadata("tags") == ["urgent", "important"]
        assert context.get_metadata("nonexistent") is None


class TestBaseAgent:
    """Test BaseAgent abstract class"""

    def test_base_agent_creation(self):
        """Test creating a base agent"""
        # This is a mock implementation since BaseAgent is abstract
        config = {"setting1": "value1"}
        agent = Mock(spec=BaseAgent)
        agent.agent_id = "test_agent"
        agent.config = config
        agent.status = AgentStatus.IDLE
        agent.message_handlers = {}
        
        assert agent.agent_id == "test_agent"
        assert agent.config == config
        assert agent.status == AgentStatus.IDLE

    def test_base_agent_status_methods(self):
        """Test agent status methods"""
        agent = Mock(spec=BaseAgent)
        agent.status = AgentStatus.IDLE
        agent.get_status = Mock(return_value=AgentStatus.IDLE)
        agent.update_status = Mock()
        
        # Test get_status
        status = agent.get_status()
        assert status == AgentStatus.IDLE
        agent.get_status.assert_called_once()
        
        # Test update_status
        agent.update_status(AgentStatus.RUNNING)
        agent.update_status.assert_called_with(AgentStatus.RUNNING)


class TestAgentRegistry:
    """Test AgentRegistry class"""

    @pytest.fixture
    def registry(self):
        """Create an AgentRegistry for testing"""
        return AgentRegistry()

    def test_registry_creation(self, registry):
        """Test creating an AgentRegistry"""
        assert registry._agents == {}

    def test_register_agent(self, registry):
        """Test registering an agent"""
        agent = Mock()
        agent.agent_id = "test_agent"
        
        registry.register(agent)
        
        assert "test_agent" in registry._agents
        assert registry._agents["test_agent"] == agent

    def test_get_existing_agent(self, registry):
        """Test getting an existing agent"""
        agent = Mock()
        agent.agent_id = "test_agent"
        registry.register(agent)
        
        retrieved = registry.get_agent("test_agent")
        assert retrieved == agent

    def test_get_nonexistent_agent(self, registry):
        """Test getting a nonexistent agent"""
        retrieved = registry.get_agent("nonexistent")
        assert retrieved is None

    def test_list_agents(self, registry):
        """Test listing registered agents"""
        agent1 = Mock()
        agent1.agent_id = "agent1"
        agent2 = Mock()
        agent2.agent_id = "agent2"
        
        registry.register(agent1)
        registry.register(agent2)
        
        agents = registry.list_agents()
        assert "agent1" in agents
        assert "agent2" in agents
        assert len(agents) == 2

    def test_unregister_existing_agent(self, registry):
        """Test unregistering an existing agent"""
        agent = Mock()
        agent.agent_id = "test_agent"
        registry.register(agent)
        
        registry.unregister("test_agent")
        assert "test_agent" not in registry._agents

    def test_unregister_nonexistent_agent(self, registry):
        """Test unregistering a nonexistent agent (should not raise)"""
        registry.unregister("nonexistent")
        assert len(registry._agents) == 0