"""
Agent implementations for the orchestrator
"""
from typing import Dict, Any, Optional, List
import asyncio
import uuid
from datetime import datetime

from ..core.interfaces import BaseAgent, AgentMessage, AgentResponse, AgentStatus, MessageType


class MockLLMAgent(BaseAgent):
    """Mock agent that simulates LLM responses"""

    def __init__(self, agent_id: str, config: Optional[Dict[str, Any]] = None):
        super().__init__(agent_id, config)
        self.llm_responses = config.get("llm_responses", {}) if config else {}
        self.processing_delay = config.get("processing_delay", 0.1) if config else 0.1

    async def initialize(self) -> bool:
        """Initialize the mock agent"""
        await asyncio.sleep(self.processing_delay)  # Simulate initialization
        self.update_status(AgentStatus.IDLE)
        return True

    async def process_message(self, message: AgentMessage) -> AgentResponse:
        """Process incoming message"""
        self.update_status(AgentStatus.RUNNING)
        
        # Simulate processing time
        await asyncio.sleep(self.processing_delay)
        
        # Generate mock response
        response_key = f"{message.message_type.value}_{message.target_agent}"
        mock_response = self.llm_responses.get(response_key, {
            "status": "processed",
            "message": f"Mock response for {message.message_type.value}",
            "data": message.payload
        })
        
        self.update_status(AgentStatus.COMPLETED)
        
        return AgentResponse(
            success=True,
            data=mock_response,
            execution_time=self.processing_delay
        )

    async def execute_task(self, task_data: Dict[str, Any]) -> AgentResponse:
        """Execute a specific task"""
        self.update_status(AgentStatus.RUNNING)
        
        # Simulate task execution
        await asyncio.sleep(self.processing_delay)
        
        task_type = task_data.get("type", "general")
        task_result = self.llm_responses.get(f"task_{task_type}", {
            "task_type": task_type,
            "result": f"Task {task_type} completed successfully",
            "input_data": task_data,
            "timestamp": datetime.now().isoformat()
        })
        
        self.update_status(AgentStatus.COMPLETED)
        
        return AgentResponse(
            success=True,
            data=task_result,
            execution_time=self.processing_delay
        )


class AnalysisAgent(MockLLMAgent):
    """Specialized agent for analysis tasks"""

    def __init__(self, agent_id: str = "analysis_agent", config: Optional[Dict[str, Any]] = None):
        default_config = {
            "processing_delay": 0.2,
            "llm_responses": {
                "task_data_analysis": {
                    "analysis_type": "data_analysis",
                    "insights": ["Data shows positive trends", "Correlation detected"],
                    "confidence": 0.85,
                    "recommendations": ["Optimize performance", "Monitor metrics"]
                },
                "task_sentiment_analysis": {
                    "analysis_type": "sentiment_analysis",
                    "sentiment": "positive",
                    "confidence": 0.92,
                    "sentiment_score": 0.78
                }
            }
        }
        if config:
            default_config.update(config)
        
        super().__init__(agent_id, default_config)

    async def analyze_data(self, data: Dict[str, Any]) -> AgentResponse:
        """Analyze specific data"""
        return await self.execute_task({
            "type": "data_analysis",
            "data": data
        })

    async def analyze_sentiment(self, text: str) -> AgentResponse:
        """Analyze sentiment of text"""
        return await self.execute_task({
            "type": "sentiment_analysis",
            "text": text
        })


class GenerationAgent(MockLLMAgent):
    """Specialized agent for content generation"""

    def __init__(self, agent_id: str = "generation_agent", config: Optional[Dict[str, Any]] = None):
        default_config = {
            "processing_delay": 0.3,
            "llm_responses": {
                "task_text_generation": {
                    "generation_type": "text_generation",
                    "generated_text": "This is a generated response based on the input.",
                    "model_used": "mock-llm-v1",
                    "tokens_used": 150
                },
                "task_code_generation": {
                    "generation_type": "code_generation",
                    "generated_code": "def hello_world():\n    print('Hello, World!')",
                    "language": "python",
                    "complexity": "simple"
                }
            }
        }
        if config:
            default_config.update(config)
        
        super().__init__(agent_id, default_config)

    async def generate_text(self, prompt: str, max_length: int = 100) -> AgentResponse:
        """Generate text from prompt"""
        return await self.execute_task({
            "type": "text_generation",
            "prompt": prompt,
            "max_length": max_length
        })

    async def generate_code(self, requirements: str, language: str = "python") -> AgentResponse:
        """Generate code from requirements"""
        return await self.execute_task({
            "type": "code_generation",
            "requirements": requirements,
            "language": language
        })


class ValidationAgent(MockLLMAgent):
    """Specialized agent for validation tasks"""

    def __init__(self, agent_id: str = "validation_agent", config: Optional[Dict[str, Any]] = None):
        default_config = {
            "processing_delay": 0.15,
            "llm_responses": {
                "task_data_validation": {
                    "validation_type": "data_validation",
                    "is_valid": True,
                    "validation_score": 0.95,
                    "issues": [],
                    "suggestions": ["Data format is correct"]
                },
                "task_schema_validation": {
                    "validation_type": "schema_validation",
                    "is_valid": True,
                    "schema_compliance": 1.0,
                    "missing_fields": [],
                    "extra_fields": []
                }
            }
        }
        if config:
            default_config.update(config)
        
        super().__init__(agent_id, default_config)

    async def validate_data(self, data: Dict[str, Any], schema: Optional[Dict[str, Any]] = None) -> AgentResponse:
        """Validate data against schema"""
        return await self.execute_task({
            "type": "data_validation",
            "data": data,
            "schema": schema
        })

    async def validate_schema(self, data: Dict[str, Any], schema: Dict[str, Any]) -> AgentResponse:
        """Validate data against schema"""
        return await self.execute_task({
            "type": "schema_validation",
            "data": data,
            "schema": schema
        })


class CoordinatorAgent(BaseAgent):
    """Coordinator agent for managing workflow execution"""

    def __init__(self, agent_id: str = "coordinator", config: Optional[Dict[str, Any]] = None):
        super().__init__(agent_id, config)
        self.agents: Dict[str, BaseAgent] = {}
        self.active_workflows: Dict[str, Dict[str, Any]] = {}

    def register_agent(self, agent: BaseAgent) -> None:
        """Register an agent with the coordinator"""
        self.agents[agent.agent_id] = agent

    async def initialize(self) -> bool:
        """Initialize the coordinator"""
        self.update_status(AgentStatus.IDLE)
        # Initialize all registered agents
        for agent in self.agents.values():
            await agent.initialize()
        return True

    async def process_message(self, message: AgentMessage) -> AgentResponse:
        """Process coordination messages"""
        self.update_status(AgentStatus.RUNNING)
        
        if message.target_agent and message.target_agent in self.agents:
            # Forward message to target agent
            target_agent = self.agents[message.target_agent]
            response = await target_agent.process_message(message)
        else:
            # Handle coordination logic
            response = AgentResponse(
                success=True,
                data={"coordinator_response": "Message processed by coordinator"}
            )
        
        self.update_status(AgentStatus.COMPLETED)
        return response

    async def execute_task(self, task_data: Dict[str, Any]) -> AgentResponse:
        """Execute coordination tasks"""
        self.update_status(AgentStatus.RUNNING)
        
        task_type = task_data.get("type")
        
        if task_type == "register_agent":
            agent = task_data.get("agent")
            if agent:
                self.register_agent(agent)
                result = {"status": "agent_registered", "agent_id": agent.agent_id}
            else:
                result = {"status": "error", "message": "No agent provided"}
        
        elif task_type == "list_agents":
            result = {
                "status": "agents_listed",
                "agents": list(self.agents.keys())
            }
        
        elif task_type == "workflow_status":
            workflow_id = task_data.get("workflow_id")
            result = {
                "status": "workflow_status",
                "workflow_id": workflow_id,
                "active_workflows": list(self.active_workflows.keys())
            }
        
        else:
            result = {"status": "unknown_task", "task_type": task_type}
        
        self.update_status(AgentStatus.COMPLETED)
        
        return AgentResponse(
            success=True,
            data=result
        )

    async def cleanup(self) -> None:
        """Cleanup coordinator and all registered agents"""
        for agent in self.agents.values():
            await agent.cleanup()
        self.agents.clear()
        self.active_workflows.clear()
        await super().cleanup()


class AgentFactory:
    """Factory for creating different types of agents"""

    @staticmethod
    def create_agent(agent_type: str, agent_id: str = None, config: Optional[Dict[str, Any]] = None) -> BaseAgent:
        """Create an agent of the specified type"""
        if agent_id is None:
            agent_id = f"{agent_type}_{uuid.uuid4().hex[:8]}"
        
        agent_types = {
            "mock": lambda: MockLLMAgent(agent_id, config),
            "analysis": lambda: AnalysisAgent(agent_id, config),
            "generation": lambda: GenerationAgent(agent_id, config),
            "validation": lambda: ValidationAgent(agent_id, config),
            "coordinator": lambda: CoordinatorAgent(agent_id, config)
        }
        
        if agent_type not in agent_types:
            raise ValueError(f"Unknown agent type: {agent_type}")
        
        return agent_types[agent_type]()

    @staticmethod
    def get_default_config(agent_type: str) -> Dict[str, Any]:
        """Get default configuration for agent type"""
        configs = {
            "mock": {"processing_delay": 0.1, "llm_responses": {}},
            "analysis": {},
            "generation": {},
            "validation": {},
            "coordinator": {}
        }
        
        return configs.get(agent_type, {})