"""Base agent class for all MetaDevDroid agents."""

from abc import ABC, abstractmethod
from typing import Any, Dict, Optional
from datetime import datetime
import uuid


class BaseAgent(ABC):
    """Base class for all agents in the system.
    
    Provides common functionality for agent lifecycle, state management,
    and integration with shared memory and orchestrator.
    """
    
    def __init__(
        self,
        agent_id: Optional[str] = None,
        name: Optional[str] = None,
        config: Optional[Dict[str, Any]] = None,
    ):
        """Initialize base agent.
        
        Args:
            agent_id: Unique identifier for this agent instance
            name: Human-readable name for the agent
            config: Configuration dictionary for agent-specific settings
        """
        self.agent_id = agent_id or str(uuid.uuid4())
        self.name = name or self.__class__.__name__
        self.config = config or {}
        self.created_at = datetime.utcnow()
        self.state: Dict[str, Any] = {}
        
    @abstractmethod
    async def execute(self, inputs: Dict[str, Any]) -> Dict[str, Any]:
        """Execute the agent's main logic.
        
        Args:
            inputs: Input data for agent execution
            
        Returns:
            Dictionary containing execution results
        """
        pass
    
    @abstractmethod
    async def validate_inputs(self, inputs: Dict[str, Any]) -> bool:
        """Validate input data before execution.
        
        Args:
            inputs: Input data to validate
            
        Returns:
            True if inputs are valid, False otherwise
        """
        pass
    
    def get_metadata(self) -> Dict[str, Any]:
        """Get agent metadata.
        
        Returns:
            Dictionary containing agent metadata
        """
        return {
            "agent_id": self.agent_id,
            "name": self.name,
            "type": self.__class__.__name__,
            "created_at": self.created_at.isoformat(),
            "config": self.config,
        }
    
    def update_state(self, key: str, value: Any) -> None:
        """Update agent state.
        
        Args:
            key: State key to update
            value: New value for the state key
        """
        self.state[key] = value
    
    def get_state(self, key: str, default: Any = None) -> Any:
        """Get value from agent state.
        
        Args:
            key: State key to retrieve
            default: Default value if key not found
            
        Returns:
            State value or default
        """
        return self.state.get(key, default)
