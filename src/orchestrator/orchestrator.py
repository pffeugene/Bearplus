from typing import Dict, Any, Optional
from datetime import datetime, timezone
import uuid

from src.agents.registry import agent_registry
from src.shared_memory.storage import SharedMemory
from src.utils.logging import get_logger
from opentelemetry import trace


tracer = trace.get_tracer(__name__)
logger = get_logger()


class Orchestrator:
    def __init__(self, shared_memory: Optional[SharedMemory] = None):
        self.shared_memory = shared_memory or SharedMemory()
        self.agent_registry = agent_registry
    
    async def invoke_agent(
        self,
        agent_name: str,
        input_data: Dict[str, Any],
        task_id: Optional[str] = None,
        **kwargs
    ) -> Dict[str, Any]:
        with tracer.start_as_current_span(f"orchestrator.invoke.{agent_name}") as span:
            if not task_id:
                task_id = str(uuid.uuid4())
            
            span.set_attribute("orchestrator.task_id", task_id)
            span.set_attribute("orchestrator.agent_name", agent_name)
            
            logger.info("Invoking agent", extra={
                "agent_name": agent_name,
                "task_id": task_id
            })
            
            try:
                task_data = {
                    "task_id": task_id,
                    "agent_name": agent_name,
                    "status": "running",
                    "created_at": datetime.now(timezone.utc).isoformat(),
                    "input": input_data
                }
                self.shared_memory.store_task(task_id, task_data)
                
                agent = self.agent_registry.create_agent(
                    agent_name,
                    shared_memory=self.shared_memory,
                    **kwargs
                )
                
                if not agent:
                    raise ValueError(f"Agent '{agent_name}' not found in registry")
                
                output = await agent.run_with_tracing(input_data)
                
                task_data["status"] = "completed"
                task_data["completed_at"] = datetime.now(timezone.utc).isoformat()
                task_data["output"] = output
                self.shared_memory.store_task(task_id, task_data)
                
                logger.info("Agent invocation completed", extra={
                    "agent_name": agent_name,
                    "task_id": task_id,
                    "status": "completed"
                })
                
                return {
                    "task_id": task_id,
                    "status": "completed",
                    "output": output
                }
                
            except Exception as e:
                logger.error("Agent invocation failed", extra={
                    "agent_name": agent_name,
                    "task_id": task_id,
                    "error": str(e)
                })
                
                task_data = {
                    "task_id": task_id,
                    "agent_name": agent_name,
                    "status": "failed",
                    "created_at": datetime.now(timezone.utc).isoformat(),
                    "completed_at": datetime.now(timezone.utc).isoformat(),
                    "error": str(e)
                }
                self.shared_memory.store_task(task_id, task_data)
                
                span.set_attribute("orchestrator.status", "failed")
                span.set_attribute("orchestrator.error", str(e))
                
                raise
    
    def get_task_status(self, task_id: str) -> Optional[Dict[str, Any]]:
        return self.shared_memory.get_task(task_id)
    
    def list_available_agents(self) -> Dict[str, Dict[str, Any]]:
        return self.agent_registry.list_agents()
