"""
Core interfaces and base classes for the orchestrator
"""
from abc import ABC, abstractmethod
from typing import Dict, Any, Optional, List
from dataclasses import dataclass
from enum import Enum
import uuid


class AgentStatus(Enum):
    """Agent execution status"""
    IDLE = "idle"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    TIMEOUT = "timeout"


class MessageType(Enum):
    """Message types for inter-agent communication"""
    REQUEST = "request"
    RESPONSE = "response"
    EVENT = "event"
    ERROR = "error"


@dataclass
class AgentMessage:
    """Base message structure for agent communication"""
    id: str
    source_agent: str
    target_agent: Optional[str]
    message_type: MessageType
    payload: Dict[str, Any]
    timestamp: float
    correlation_id: Optional[str] = None


@dataclass
class AgentResponse:
    """Base response structure for agent communication"""
    success: bool
    data: Optional[Dict[str, Any]] = None
    error: Optional[str] = None
    execution_time: Optional[float] = None


class BaseAgent(ABC):
    """Abstract base class for all agents"""

    def __init__(self, agent_id: str, config: Optional[Dict[str, Any]] = None):
        self.agent_id = agent_id
        self.config = config or {}
        self.status = AgentStatus.IDLE
        self.message_handlers: Dict[MessageType, callable] = {}

    @abstractmethod
    async def initialize(self) -> bool:
        """Initialize the agent"""
        pass

    @abstractmethod
    async def process_message(self, message: AgentMessage) -> AgentResponse:
        """Process incoming message and return response"""
        pass

    @abstractmethod
    async def execute_task(self, task_data: Dict[str, Any]) -> AgentResponse:
        """Execute a specific task"""
        pass

    async def cleanup(self) -> None:
        """Cleanup resources"""
        self.status = AgentStatus.IDLE

    def get_status(self) -> AgentStatus:
        """Get current agent status"""
        return self.status

    def update_status(self, status: AgentStatus) -> None:
        """Update agent status"""
        self.status = status


class AgentRegistry:
    """Registry for managing agent instances"""

    def __init__(self):
        self._agents: Dict[str, BaseAgent] = {}

    def register(self, agent: BaseAgent) -> None:
        """Register an agent"""
        self._agents[agent.agent_id] = agent

    def get_agent(self, agent_id: str) -> Optional[BaseAgent]:
        """Get agent by ID"""
        return self._agents.get(agent_id)

    def list_agents(self) -> List[str]:
        """List all registered agent IDs"""
        return list(self._agents.keys())

    def unregister(self, agent_id: str) -> None:
        """Unregister an agent"""
        if agent_id in self._agents:
            del self._agents[agent_id]


class WorkflowContext:
    """Context for workflow execution"""

    def __init__(self, workflow_id: str = None):
        self.workflow_id = workflow_id or str(uuid.uuid4())
        self.data: Dict[str, Any] = {}
        self.metadata: Dict[str, Any] = {}
        self.start_time = None
        self.end_time = None

    def set_data(self, key: str, value: Any) -> None:
        """Set workflow data"""
        self.data[key] = value

    def get_data(self, key: str, default: Any = None) -> Any:
        """Get workflow data"""
        return self.data.get(key, default)

    def set_metadata(self, key: str, value: Any) -> None:
        """Set workflow metadata"""
        self.metadata[key] = value

    def get_metadata(self, key: str, default: Any = None) -> Any:
        """Get workflow metadata"""
        return self.metadata.get(key, default)