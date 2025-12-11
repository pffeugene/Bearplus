"""Base agent class using LangChain/LangGraph."""

import logging
from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional

from langchain_core.prompts import ChatPromptTemplate, PromptTemplate
from langchain_core.tools import Tool
from langchain_core.language_models import BaseChatModel
from langchain_openai import ChatOpenAI
from langgraph.graph import StateGraph

from ..memory.shared_memory import SharedMemory

logger = logging.getLogger(__name__)


class Agent(ABC):
    """Base class for all agents in the MetaDevDroid system.

    Provides common utilities for:
    - LangChain LLM integration
    - Prompt template management
    - Tool usage
    - State management with LangGraph
    - Telemetry and logging
    """

    def __init__(
        self,
        name: str,
        llm: Optional[BaseChatModel] = None,
        memory: Optional[SharedMemory] = None,
        tools: Optional[List[Tool]] = None,
    ):
        """Initialize the agent.

        Args:
            name: Agent name
            llm: Language model to use (defaults to GPT-4)
            memory: Shared memory instance
            tools: List of tools available to the agent
        """
        self.name = name
        self.llm = llm or ChatOpenAI(model="gpt-4", temperature=0.7)
        self.memory = memory
        self.tools = tools or []
        self.graph: Optional[StateGraph] = None
        logger.info(f"Initialized agent: {name}")

    def create_prompt_template(
        self, template: str, input_variables: List[str]
    ) -> ChatPromptTemplate:
        """Create a chat prompt template.

        Args:
            template: Template string with placeholders
            input_variables: List of variable names in the template

        Returns:
            ChatPromptTemplate instance
        """
        return ChatPromptTemplate.from_template(template)

    def create_simple_prompt(self, template: str, input_variables: List[str]) -> PromptTemplate:
        """Create a simple prompt template.

        Args:
            template: Template string with placeholders
            input_variables: List of variable names in the template

        Returns:
            PromptTemplate instance
        """
        return PromptTemplate(template=template, input_variables=input_variables)

    def invoke_llm(self, prompt: str, **kwargs) -> str:
        """Invoke the LLM with a prompt.

        Args:
            prompt: Prompt text
            **kwargs: Additional arguments for the LLM

        Returns:
            LLM response text
        """
        logger.debug(f"[{self.name}] Invoking LLM with prompt length: {len(prompt)}")
        response = self.llm.invoke(prompt, **kwargs)
        logger.debug(f"[{self.name}] Received LLM response length: {len(response.content)}")
        return response.content

    def log_telemetry(self, event: str, data: Dict[str, Any]):
        """Log telemetry event.

        Args:
            event: Event name
            data: Event data
        """
        logger.info(f"[{self.name}] TELEMETRY - {event}: {data}")

    def build_graph(self) -> StateGraph:
        """Build the LangGraph state graph for this agent.

        Returns:
            StateGraph instance

        This method should be overridden by subclasses to define
        their specific workflow.
        """
        raise NotImplementedError("Subclasses must implement build_graph()")

    @abstractmethod
    async def run(self, input_data: Dict[str, Any]) -> Dict[str, Any]:
        """Execute the agent's main workflow.

        Args:
            input_data: Input data for the agent

        Returns:
            Output data from the agent

        This method must be implemented by all agent subclasses.
        """
        pass

    def emit_start_event(self, input_data: Dict[str, Any]):
        """Emit agent start event."""
        self.log_telemetry("agent_start", {"input": input_data})

    def emit_complete_event(self, output_data: Dict[str, Any]):
        """Emit agent completion event."""
        self.log_telemetry("agent_complete", {"output_keys": list(output_data.keys())})

    def emit_error_event(self, error: Exception):
        """Emit agent error event."""
        self.log_telemetry("agent_error", {"error": str(error), "type": type(error).__name__})
