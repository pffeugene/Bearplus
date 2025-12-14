"""
Orchestrator for coordinating agent workflows in MetaDevDroid.
"""

import logging
import asyncio
from typing import Dict, Any, Optional, List
from datetime import datetime

from ..agents.engineer import EngineerAgent
from ..langgraph import LangGraphEngineer
from ..memory import SharedMemory
from ..models import (
    EngineerRequest, EngineerResponse, ArchitectOutput, TaskStatus
)


class Orchestrator:
    """
    Main orchestrator for coordinating agent workflows.
    Registers and manages agents in the proper execution order.
    """
    
    def __init__(self, memory: Optional[SharedMemory] = None, llm_client=None):
        self.memory = memory or SharedMemory()
        self.llm_client = llm_client
        self.logger = logging.getLogger(__name__)
        
        # Initialize agents
        self.agents = {}
        self.workflow_engines = {}
        
        # Register agents
        self._register_agents()
        
        self.logger.info("Orchestrator initialized with agents: %s", list(self.agents.keys()))
    
    def _register_agents(self):
        """Register all available agents in execution order."""
        # Register Engineer agent (positioned after Architect)
        self._register_engineer_agent()
        
        # TODO: Register other agents when implemented:
        # - Architect agent
        # - Tester agent
        # - Reviewer agent
        # - Deployer agent
    
    def _register_engineer_agent(self):
        """Register the Engineer agent."""
        engineer_agent = EngineerAgent(self.memory, self.llm_client)
        langgraph_engineer = LangGraphEngineer(engineer_agent)
        
        self.agents["engineer"] = engineer_agent
        self.workflow_engines["engineer"] = langgraph_engineer
        
        self.logger.info("Engineer agent registered successfully")
    
    async def submit_engineer_task(self, request: EngineerRequest) -> EngineerResponse:
        """
        Submit a task to the Engineer agent.
        
        Args:
            request: EngineerRequest containing task details
            
        Returns:
            EngineerResponse with task results
        """
        self.logger.info(f"Submitting engineer task: {request.task_id}")
        
        try:
            # Validate request
            if "engineer" not in self.workflow_engines:
                raise ValueError("Engineer agent not available")
            
            # Execute through LangGraph workflow
            workflow_engine = self.workflow_engines["engineer"]
            response = await workflow_engine.execute_workflow(request)
            
            self.logger.info(f"Engineer task completed: {response.status.value}")
            return response
            
        except Exception as e:
            self.logger.error(f"Engineer task failed: {e}")
            return EngineerResponse(
                task_id=request.task_id,
                status=TaskStatus.FAILED,
                error_message=str(e)
            )
    
    def get_agent_status(self) -> Dict[str, Any]:
        """Get status of all registered agents."""
        status = {
            "orchestrator": {
                "status": "running",
                "timestamp": datetime.now().isoformat(),
                "registered_agents": list(self.agents.keys())
            },
            "agents": {}
        }
        
        for agent_name, agent in self.agents.items():
            status["agents"][agent_name] = {
                "available": True,
                "type": type(agent).__name__,
                "capabilities": getattr(agent, "supported_languages", [])
            }
        
        return status
    
    def get_memory_stats(self) -> Dict[str, Any]:
        """Get statistics from shared memory."""
        try:
            recent_blueprints = self.memory.get_recent_blueprints(5)
            
            return {
                "recent_blueprints_count": len(recent_blueprints),
                "recent_blueprints": [
                    {
                        "id": bp.id,
                        "name": bp.name,
                        "language": bp.language.value,
                        "created_at": bp.created_at.isoformat()
                    }
                    for bp in recent_blueprints
                ],
                "db_path": str(self.memory.db_path),
                "chroma_path": str(self.memory.chroma_path)
            }
        except Exception as e:
            self.logger.error(f"Failed to get memory stats: {e}")
            return {"error": str(e)}