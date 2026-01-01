"""Base agent class providing common functionality for all agents."""

from abc import ABC, abstractmethod
from typing import Dict, Any, Optional, List
from datetime import datetime

from langchain.agents import AgentExecutor, create_openai_tools_agent
from langchain.prompts import PromptTemplate
from langchain.tools import BaseTool
from langchain_ollama import ChatOllama

from metadevdroid.core.logging import get_logger
from metadevdroid.core.config import get_config as get_settings
from metadevdroid.memory.rag_service import RAGService
from metadevdroid.memory.session_cache import SessionCache

logger = get_logger(__name__)


class BaseAgent(ABC):
    """Base agent class with common functionality for all agents."""

    def __init__(
        self,
        agent_id: str,
        name: str,
        description: str,
        tools: Optional[List[BaseTool]] = None,
        system_prompt: Optional[str] = None
    ) -> None:
        """Initialize base agent.
        
        Args:
            agent_id: Unique identifier for the agent
            name: Agent name
            description: Agent description
            tools: List of tools available to the agent
            system_prompt: Custom system prompt
        """
        self.agent_id = agent_id
        self.name = name
        self.description = description
        self.tools = tools or []
        self.settings = get_settings()
        
        # Initialize LLM
        self.llm = ChatOllama(
            model=self.settings.ollama_model,
            base_url=self.settings.ollama_base_url,
            temperature=0.7,
            debug=self.settings.langchain_debug
        )
        
        # Initialize memory components
        self.rag_service = RAGService(collection_name=f"agent_{agent_id}")
        self.session_cache = SessionCache()
        
        # Set default system prompt
        self.system_prompt = system_prompt or self._get_default_system_prompt()
        
        # Initialize agent
        self.agent_executor = None
        self._setup_agent()
        
        logger.info(f"Initialized agent: {name} ({agent_id})")

    @abstractmethod
    def _get_default_system_prompt(self) -> str:
        """Get the default system prompt for this agent type."""
        pass

    def _setup_agent(self) -> None:
        """Setup the LangChain agent."""
        prompt = PromptTemplate(
            input_variables=["input", "chat_history", "agent_scratchpad"],
            template=self.system_prompt
        )
        
        # Create the agent
        agent = create_openai_tools_agent(
            llm=self.llm,
            tools=self.tools,
            prompt=prompt
        )
        
        # Create agent executor
        self.agent_executor = AgentExecutor(
            agent=agent,
            tools=self.tools,
            verbose=self.settings.langchain_debug,
            max_iterations=10,
            max_execution_time=60,
            early_stopping_method="generate"
        )

    async def execute(
        self,
        query: str,
        session_id: Optional[str] = None,
        context: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """Execute the agent with a query.
        
        Args:
            query: User query
            session_id: Optional session identifier for context
            context: Optional additional context
            
        Returns:
            Execution result dictionary
        """
        try:
            start_time = datetime.now()
            
            # Get session context if session_id provided
            chat_history = []
            if session_id:
                session_data = await self.session_cache.get_session_data(session_id)
                chat_history = session_data.get('chat_history', [])
            
            # Prepare input
            input_data = {
                "input": query,
                "chat_history": chat_history,
                "agent_scratchpad": ""
            }
            
            # Add additional context if provided
            if context:
                input_data.update(context)
            
            # Execute the agent
            result = await self.agent_executor.ainvoke(input_data)
            
            # Update session history if session_id provided
            if session_id:
                chat_history.append({"query": query, "response": result["output"]})
                await self.session_cache.set_session_data(
                    session_id=session_id,
                    data={"chat_history": chat_history}
                )
            
            execution_time = (datetime.now() - start_time).total_seconds()
            
            logger.info(f"Agent {self.agent_id} executed query in {execution_time:.2f}s")
            
            return {
                "query": query,
                "response": result["output"],
                "agent_id": self.agent_id,
                "session_id": session_id,
                "execution_time": execution_time,
                "timestamp": start_time.isoformat()
            }
            
        except Exception as e:
            logger.error(f"Agent {self.agent_id} execution failed: {e}")
            return {
                "query": query,
                "error": str(e),
                "agent_id": self.agent_id,
                "session_id": session_id,
                "timestamp": datetime.now().isoformat()
            }

    def add_tool(self, tool: BaseTool) -> None:
        """Add a tool to the agent.
        
        Args:
            tool: Tool to add
        """
        self.tools.append(tool)
        # Re-initialize agent with new tool
        self._setup_agent()

    async def get_memory_summary(self, session_id: str) -> Dict[str, Any]:
        """Get memory summary for a session.
        
        Args:
            session_id: Session identifier
            
        Returns:
            Memory summary
        """
        session_data = await self.session_cache.get_session_data(session_id)
        rag_stats = self.rag_service.get_collection_stats()
        
        return {
            "session_id": session_id,
            "agent_id": self.agent_id,
            "chat_history_count": len(session_data.get('chat_history', [])),
            "vector_store_stats": rag_stats,
            "available_tools": [tool.name for tool in self.tools]
        }

    async def clear_memory(self, session_id: Optional[str] = None) -> None:
        """Clear memory for a session or all sessions.
        
        Args:
            session_id: Optional session ID to clear specific session
        """
        if session_id:
            await self.session_cache.clear_pattern(f"session:{session_id}:*")
            logger.info(f"Cleared memory for session: {session_id}")
        else:
            # Clear all sessions for this agent
            await self.session_cache.clear_pattern(f"session:*")
            logger.info(f"Cleared all memory for agent: {self.agent_id}")

    async def close(self) -> None:
        """Close the agent and cleanup resources."""
        try:
            await self.session_cache.close()
            logger.info(f"Closed agent: {self.agent_id}")
        except Exception as e:
            logger.error(f"Error closing agent {self.agent_id}: {e}")

    def get_info(self) -> Dict[str, Any]:
        """Get agent information.
        
        Returns:
            Agent information dictionary
        """
        return {
            "agent_id": self.agent_id,
            "name": self.name,
            "description": self.description,
            "tools": [tool.name for tool in self.tools],
            "llm_model": self.settings.ollama_model,
            "system_prompt_length": len(self.system_prompt)
        }