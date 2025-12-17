"""
Unit tests for agent implementations
"""
import pytest
import asyncio
from unittest.mock import Mock, AsyncMock

from src.orchestrator.agents import (
    MockLLMAgent, AnalysisAgent, GenerationAgent, 
    ValidationAgent, CoordinatorAgent, AgentFactory
)
from src.orchestrator.core.interfaces import (
    AgentMessage, AgentResponse, AgentStatus, MessageType
)


class TestMockLLMAgent:
    """Test MockLLMAgent class"""

    @pytest.fixture
    def mock_agent(self):
        """Create a MockLLMAgent for testing"""
        config = {
            "processing_delay": 0.01,
            "llm_responses": {
                "task_test_task": {"result": "test_result"},
                "request_target": {"status": "processed"}
            }
        }
        return MockLLMAgent("mock_agent", config)

    @pytest.mark.asyncio
    async def test_initialize(self, mock_agent):
        """Test agent initialization"""
        result = await mock_agent.initialize()
        
        assert result is True
        assert mock_agent.get_status() == AgentStatus.IDLE

    @pytest.mark.asyncio
    async def test_process_message_success(self, mock_agent):
        """Test successful message processing"""
        await mock_agent.initialize()
        
        message = AgentMessage(
            id="msg_1",
            source_agent="sender",
            target_agent="mock_agent",
            message_type=MessageType.REQUEST,
            payload={"data": "test_data"},
            timestamp=1234567890.0
        )
        
        response = await mock_agent.process_message(message)
        
        assert response.success is True
        assert response.data is not None
        assert response.execution_time is not None

    @pytest.mark.asyncio
    async def test_process_message_default_response(self, mock_agent):
        """Test message processing with default response"""
        await mock_agent.initialize()
        
        message = AgentMessage(
            id="msg_2",
            source_agent="sender",
            target_agent="mock_agent",
            message_type=MessageType.REQUEST,
            payload={"data": "test_data"},
            timestamp=1234567891.0
        )
        
        response = await mock_agent.process_message(message)
        
        # Should use default response since no specific pattern matches
        assert response.success is True
        assert "message" in response.data

    @pytest.mark.asyncio
    async def test_execute_task_success(self, mock_agent):
        """Test successful task execution"""
        await mock_agent.initialize()
        
        task_data = {"type": "test_task", "input": "test_input"}
        response = await mock_agent.execute_task(task_data)
        
        assert response.success is True
        assert response.data is not None
        assert response.execution_time is not None

    @pytest.mark.asyncio
    async def test_execute_task_default_response(self, mock_agent):
        """Test task execution with default response"""
        await mock_agent.initialize()
        
        task_data = {"type": "unknown_task"}
        response = await mock_agent.execute_task(task_data)
        
        # Should use default task response
        assert response.success is True
        assert "task_type" in response.data
        assert response.data["task_type"] == "unknown_task"

    @pytest.mark.asyncio
    async def test_status_updates(self, mock_agent):
        """Test status updates during execution"""
        await mock_agent.initialize()
        
        assert mock_agent.get_status() == AgentStatus.IDLE
        
        # Start processing
        message = AgentMessage(
            id="msg_3",
            source_agent="sender",
            target_agent="mock_agent",
            message_type=MessageType.REQUEST,
            payload={"data": "test"},
            timestamp=1234567892.0
        )
        
        response = await mock_agent.process_message(message)
        
        # Status should return to completed
        assert mock_agent.get_status() == AgentStatus.COMPLETED


class TestAnalysisAgent:
    """Test AnalysisAgent class"""

    @pytest.fixture
    def analysis_agent(self):
        """Create an AnalysisAgent for testing"""
        return AnalysisAgent("analysis_agent")

    @pytest.mark.asyncio
    async def test_initialize(self, analysis_agent):
        """Test AnalysisAgent initialization"""
        result = await analysis_agent.initialize()
        assert result is True
        assert analysis_agent.get_status() == AgentStatus.IDLE

    @pytest.mark.asyncio
    async def test_analyze_data(self, analysis_agent):
        """Test data analysis"""
        await analysis_agent.initialize()
        
        test_data = {"sales": [100, 200, 150], "region": "north"}
        response = await analysis_agent.analyze_data(test_data)
        
        assert response.success is True
        assert response.data["analysis_type"] == "data_analysis"
        assert "insights" in response.data
        assert "confidence" in response.data

    @pytest.mark.asyncio
    async def test_analyze_sentiment(self, analysis_agent):
        """Test sentiment analysis"""
        await analysis_agent.initialize()
        
        text = "This product is amazing!"
        response = await analysis_agent.analyze_sentiment(text)
        
        assert response.success is True
        assert response.data["analysis_type"] == "sentiment_analysis"
        assert "sentiment" in response.data
        assert "confidence" in response.data

    @pytest.mark.asyncio
    async def test_execute_task_data_analysis(self, analysis_agent):
        """Test executing data analysis task"""
        await analysis_agent.initialize()
        
        task_data = {
            "type": "data_analysis",
            "data": {"metric": "revenue", "value": 1000}
        }
        response = await analysis_agent.execute_task(task_data)
        
        assert response.success is True
        assert response.data["analysis_type"] == "data_analysis"

    @pytest.mark.asyncio
    async def test_execute_task_sentiment_analysis(self, analysis_agent):
        """Test executing sentiment analysis task"""
        await analysis_agent.initialize()
        
        task_data = {
            "type": "sentiment_analysis",
            "text": "I love this feature"
        }
        response = await analysis_agent.execute_task(task_data)
        
        assert response.success is True
        assert response.data["analysis_type"] == "sentiment_analysis"


class TestGenerationAgent:
    """Test GenerationAgent class"""

    @pytest.fixture
    def generation_agent(self):
        """Create a GenerationAgent for testing"""
        return GenerationAgent("generation_agent")

    @pytest.mark.asyncio
    async def test_initialize(self, generation_agent):
        """Test GenerationAgent initialization"""
        result = await generation_agent.initialize()
        assert result is True
        assert generation_agent.get_status() == AgentStatus.IDLE

    @pytest.mark.asyncio
    async def test_generate_text(self, generation_agent):
        """Test text generation"""
        await generation_agent.initialize()
        
        prompt = "Generate a summary of quarterly results"
        response = await generation_agent.generate_text(prompt, max_length=100)
        
        assert response.success is True
        assert response.data["generation_type"] == "text_generation"
        assert "generated_text" in response.data
        assert "tokens_used" in response.data

    @pytest.mark.asyncio
    async def test_generate_code(self, generation_agent):
        """Test code generation"""
        await generation_agent.initialize()
        
        requirements = "Create a function to calculate fibonacci"
        response = await generation_agent.generate_code(requirements, "python")
        
        assert response.success is True
        assert response.data["generation_type"] == "code_generation"
        assert "generated_code" in response.data
        assert response.data["language"] == "python"

    @pytest.mark.asyncio
    async def test_execute_task_text_generation(self, generation_agent):
        """Test executing text generation task"""
        await generation_agent.initialize()
        
        task_data = {
            "type": "text_generation",
            "prompt": "Write a haiku about testing",
            "max_length": 50
        }
        response = await generation_agent.execute_task(task_data)
        
        assert response.success is True
        assert response.data["generation_type"] == "text_generation"

    @pytest.mark.asyncio
    async def test_execute_task_code_generation(self, generation_agent):
        """Test executing code generation task"""
        await generation_agent.initialize()
        
        task_data = {
            "type": "code_generation",
            "requirements": "Create a REST API endpoint",
            "language": "python"
        }
        response = await generation_agent.execute_task(task_data)
        
        assert response.success is True
        assert response.data["generation_type"] == "code_generation"


class TestValidationAgent:
    """Test ValidationAgent class"""

    @pytest.fixture
    def validation_agent(self):
        """Create a ValidationAgent for testing"""
        return ValidationAgent("validation_agent")

    @pytest.mark.asyncio
    async def test_initialize(self, validation_agent):
        """Test ValidationAgent initialization"""
        result = await validation_agent.initialize()
        assert result is True
        assert validation_agent.get_status() == AgentStatus.IDLE

    @pytest.mark.asyncio
    async def test_validate_data(self, validation_agent):
        """Test data validation"""
        await validation_agent.initialize()
        
        test_data = {"name": "John", "age": 30, "email": "john@example.com"}
        response = await validation_agent.validate_data(test_data)
        
        assert response.success is True
        assert response.data["validation_type"] == "data_validation"
        assert "is_valid" in response.data
        assert "validation_score" in response.data

    @pytest.mark.asyncio
    async def test_validate_schema(self, validation_agent):
        """Test schema validation"""
        await validation_agent.initialize()
        
        test_data = {"field1": "value1", "field2": 123}
        schema = {
            "type": "object",
            "properties": {
                "field1": {"type": "string"},
                "field2": {"type": "number"}
            }
        }
        
        response = await validation_agent.validate_schema(test_data, schema)
        
        assert response.success is True
        assert response.data["validation_type"] == "schema_validation"
        assert "is_valid" in response.data
        assert "schema_compliance" in response.data

    @pytest.mark.asyncio
    async def test_execute_task_data_validation(self, validation_agent):
        """Test executing data validation task"""
        await validation_agent.initialize()
        
        task_data = {
            "type": "data_validation",
            "data": {"temperature": 25.5, "humidity": 60}
        }
        response = await validation_agent.execute_task(task_data)
        
        assert response.success is True
        assert response.data["validation_type"] == "data_validation"

    @pytest.mark.asyncio
    async def test_execute_task_schema_validation(self, validation_agent):
        """Test executing schema validation task"""
        await validation_agent.initialize()
        
        task_data = {
            "type": "schema_validation",
            "data": {"id": 123, "name": "test"},
            "schema": {"id": "number", "name": "string"}
        }
        response = await validation_agent.execute_task(task_data)
        
        assert response.success is True
        assert response.data["validation_type"] == "schema_validation"


class TestCoordinatorAgent:
    """Test CoordinatorAgent class"""

    @pytest.fixture
    def coordinator_agent(self):
        """Create a CoordinatorAgent for testing"""
        return CoordinatorAgent("coordinator")

    @pytest.mark.asyncio
    async def test_initialize(self, coordinator_agent):
        """Test CoordinatorAgent initialization"""
        result = await coordinator_agent.initialize()
        assert result is True
        assert coordinator_agent.get_status() == AgentStatus.IDLE

    def test_register_agent(self, coordinator_agent):
        """Test registering an agent"""
        mock_agent = Mock()
        mock_agent.agent_id = "test_agent"
        
        coordinator_agent.register_agent(mock_agent)
        
        assert "test_agent" in coordinator_agent.agents
        assert coordinator_agent.agents["test_agent"] == mock_agent

    @pytest.mark.asyncio
    async def test_process_message_forward_to_agent(self, coordinator_agent):
        """Test forwarding message to target agent"""
        # Register a mock target agent
        target_agent = Mock()
        target_agent.agent_id = "target_agent"
        target_agent.process_message = AsyncMock(return_value=AgentResponse(success=True))
        target_agent.initialize = AsyncMock(return_value=True)
        coordinator_agent.register_agent(target_agent)
        
        await coordinator_agent.initialize()
        
        message = AgentMessage(
            id="msg_1",
            source_agent="sender",
            target_agent="target_agent",
            message_type=MessageType.REQUEST,
            payload={"action": "test"},
            timestamp=1234567890.0
        )
        
        response = await coordinator_agent.process_message(message)
        
        # Should forward to target agent
        target_agent.process_message.assert_called_once_with(message)
        assert response.success is True

    @pytest.mark.asyncio
    async def test_process_message_coordination(self, coordinator_agent):
        """Test processing message for coordination"""
        await coordinator_agent.initialize()
        
        message = AgentMessage(
            id="msg_2",
            source_agent="sender",
            target_agent=None,  # No specific target
            message_type=MessageType.REQUEST,
            payload={"action": "coordinate"},
            timestamp=1234567891.0
        )
        
        response = await coordinator_agent.process_message(message)
        
        assert response.success is True
        assert "coordinator_response" in response.data

    @pytest.mark.asyncio
    async def test_execute_task_register_agent(self, coordinator_agent):
        """Test registering agent task"""
        await coordinator_agent.initialize()
        
        mock_agent = Mock()
        mock_agent.agent_id = "new_agent"
        
        task_data = {
            "type": "register_agent",
            "agent": mock_agent
        }
        
        response = await coordinator_agent.execute_task(task_data)
        
        assert response.success is True
        assert response.data["status"] == "agent_registered"
        assert response.data["agent_id"] == "new_agent"

    @pytest.mark.asyncio
    async def test_execute_task_list_agents(self, coordinator_agent):
        """Test listing agents task"""
        # Register some agents
        agent1 = Mock()
        agent1.agent_id = "agent1"
        agent1.initialize = AsyncMock(return_value=True)
        agent2 = Mock()
        agent2.agent_id = "agent2"
        agent2.initialize = AsyncMock(return_value=True)
        
        coordinator_agent.register_agent(agent1)
        coordinator_agent.register_agent(agent2)
        
        await coordinator_agent.initialize()
        
        task_data = {"type": "list_agents"}
        response = await coordinator_agent.execute_task(task_data)
        
        assert response.success is True
        assert response.data["status"] == "agents_listed"
        assert "agent1" in response.data["agents"]
        assert "agent2" in response.data["agents"]

    @pytest.mark.asyncio
    async def test_execute_task_workflow_status(self, coordinator_agent):
        """Test workflow status task"""
        await coordinator_agent.initialize()
        
        task_data = {
            "type": "workflow_status",
            "workflow_id": "test_workflow"
        }
        
        response = await coordinator_agent.execute_task(task_data)
        
        assert response.success is True
        assert response.data["status"] == "workflow_status"
        assert response.data["workflow_id"] == "test_workflow"

    @pytest.mark.asyncio
    async def test_execute_task_unknown(self, coordinator_agent):
        """Test unknown task type"""
        await coordinator_agent.initialize()
        
        task_data = {"type": "unknown_task"}
        response = await coordinator_agent.execute_task(task_data)
        
        assert response.success is True
        assert response.data["status"] == "unknown_task"
        assert response.data["task_type"] == "unknown_task"

    @pytest.mark.asyncio
    async def test_cleanup(self, coordinator_agent):
        """Test coordinator cleanup"""
        # Register some agents
        agent1 = Mock()
        agent1.agent_id = "agent1"
        agent1.cleanup = AsyncMock()
        agent2 = Mock()
        agent2.agent_id = "agent2"
        agent2.cleanup = AsyncMock()
        
        coordinator_agent.register_agent(agent1)
        coordinator_agent.register_agent(agent2)
        
        await coordinator_agent.cleanup()
        
        # Should cleanup all agents
        agent1.cleanup.assert_called_once()
        agent2.cleanup.assert_called_once()
        
        # Should clear agent registry
        assert len(coordinator_agent.agents) == 0


class TestAgentFactory:
    """Test AgentFactory class"""

    def test_create_mock_agent(self):
        """Test creating a mock agent"""
        agent = AgentFactory.create_agent("mock", "test_agent")
        
        assert isinstance(agent, MockLLMAgent)
        assert agent.agent_id == "test_agent"

    def test_create_analysis_agent(self):
        """Test creating an analysis agent"""
        agent = AgentFactory.create_agent("analysis", "analysis_agent")
        
        assert isinstance(agent, AnalysisAgent)
        assert agent.agent_id == "analysis_agent"

    def test_create_generation_agent(self):
        """Test creating a generation agent"""
        agent = AgentFactory.create_agent("generation", "gen_agent")
        
        assert isinstance(agent, GenerationAgent)
        assert agent.agent_id == "gen_agent"

    def test_create_validation_agent(self):
        """Test creating a validation agent"""
        agent = AgentFactory.create_agent("validation", "val_agent")
        
        assert isinstance(agent, ValidationAgent)
        assert agent.agent_id == "val_agent"

    def test_create_coordinator_agent(self):
        """Test creating a coordinator agent"""
        agent = AgentFactory.create_agent("coordinator", "coord_agent")
        
        assert isinstance(agent, CoordinatorAgent)
        assert agent.agent_id == "coord_agent"

    def test_create_agent_auto_id(self):
        """Test creating agent with auto-generated ID"""
        agent = AgentFactory.create_agent("mock")
        
        assert agent.agent_id is not None
        assert len(agent.agent_id) > 0

    def test_create_agent_with_config(self):
        """Test creating agent with custom config"""
        config = {"custom_setting": "test_value"}
        agent = AgentFactory.create_agent("mock", "config_agent", config)
        
        assert agent.config["custom_setting"] == "test_value"

    def test_create_unknown_agent_type(self):
        """Test creating unknown agent type raises error"""
        with pytest.raises(ValueError, match="Unknown agent type"):
            AgentFactory.create_agent("unknown_type")

    def test_get_default_config_mock(self):
        """Test getting default config for mock agent"""
        config = AgentFactory.get_default_config("mock")
        
        assert "processing_delay" in config
        assert "llm_responses" in config

    def test_get_default_config_unknown(self):
        """Test getting default config for unknown type"""
        config = AgentFactory.get_default_config("unknown")
        
        assert config == {}