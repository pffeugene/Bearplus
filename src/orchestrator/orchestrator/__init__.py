"""
Orchestrator for managing multi-agent workflows
"""
from typing import Dict, Any, Optional, List, Callable
import asyncio
import uuid
from datetime import datetime

from ..core.interfaces import BaseAgent, WorkflowContext, AgentMessage, AgentResponse, MessageType


class WorkflowStep:
    """Individual step in a workflow"""

    def __init__(self, step_id: str, agent_type: str, action: str, 
                 config: Optional[Dict[str, Any]] = None):
        self.step_id = step_id
        self.agent_type = agent_type
        self.action = action
        self.config = config or {}
        self.dependencies: List[str] = []
        self.condition: Optional[Callable] = None

    def add_dependency(self, step_id: str) -> None:
        """Add a dependency to this step"""
        if step_id not in self.dependencies:
            self.dependencies.append(step_id)

    def set_condition(self, condition: Callable) -> None:
        """Set a condition for executing this step"""
        self.condition = condition


class WorkflowDefinition:
    """Definition of a workflow with its steps"""

    def __init__(self, workflow_id: str, name: str, description: str = ""):
        self.workflow_id = workflow_id
        self.name = name
        self.description = description
        self.steps: Dict[str, WorkflowStep] = {}
        self.entry_point: Optional[str] = None
        self.created_at = datetime.now()

    def add_step(self, step: WorkflowStep) -> None:
        """Add a step to the workflow"""
        self.steps[step.step_id] = step

    def set_entry_point(self, step_id: str) -> None:
        """Set the entry point for the workflow"""
        if step_id not in self.steps:
            raise ValueError(f"Step {step_id} not found in workflow")
        self.entry_point = step_id

    def get_execution_order(self) -> List[str]:
        """Get the execution order based on dependencies"""
        # Simple topological sort
        visited = set()
        temp_visited = set()
        execution_order = []

        def visit(step_id: str):
            if step_id in temp_visited:
                raise ValueError(f"Circular dependency detected involving step {step_id}")
            
            if step_id not in visited:
                temp_visited.add(step_id)
                
                if step_id in self.steps:
                    for dependency in self.steps[step_id].dependencies:
                        visit(dependency)
                
                temp_visited.remove(step_id)
                visited.add(step_id)
                execution_order.append(step_id)

        if self.entry_point:
            visit(self.entry_point)
        
        # Add any unvisited steps
        for step_id in self.steps:
            if step_id not in visited:
                visit(step_id)

        return execution_order


class WorkflowExecutor:
    """Executes workflows using available agents"""

    def __init__(self, agent_registry: BaseAgent):
        self.agent_registry = agent_registry
        self.execution_history: Dict[str, Dict[str, Any]] = {}

    async def execute_workflow(self, workflow: WorkflowDefinition, 
                             context: WorkflowContext,
                             agent_factory: Callable = None) -> Dict[str, Any]:
        """Execute a workflow"""
        execution_id = str(uuid.uuid4())
        context.workflow_id = execution_id
        context.start_time = datetime.now()
        
        execution_info = {
            "execution_id": execution_id,
            "workflow_id": workflow.workflow_id,
            "status": "running",
            "steps_completed": [],
            "steps_failed": [],
            "start_time": context.start_time,
            "end_time": None,
            "error": None
        }
        
        try:
            # Get execution order
            execution_order = workflow.get_execution_order()
            
            # Execute steps in order
            for step_id in execution_order:
                step = workflow.steps[step_id]
                
                # Check condition if set
                if step.condition and not step.condition(context):
                    execution_info["steps_skipped"].append(step_id)
                    continue
                
                # Execute step
                step_result = await self._execute_step(step, context, agent_factory)
                
                if step_result["success"]:
                    execution_info["steps_completed"].append(step_id)
                    # Store step result in context
                    context.set_data(f"step_{step_id}_result", step_result["data"])
                else:
                    execution_info["steps_failed"].append(step_id)
                    execution_info["error"] = step_result["error"]
                    break
            
            execution_info["status"] = "completed" if not execution_info["steps_failed"] else "failed"
            
        except Exception as e:
            execution_info["status"] = "error"
            execution_info["error"] = str(e)
        
        finally:
            context.end_time = datetime.now()
            execution_info["end_time"] = context.end_time
            
            # Store execution history
            self.execution_history[execution_id] = execution_info
        
        return {
            "execution_id": execution_id,
            "status": execution_info["status"],
            "context": context,
            "summary": {
                "steps_completed": len(execution_info["steps_completed"]),
                "steps_failed": len(execution_info["steps_failed"]),
                "execution_time": (context.end_time - context.start_time).total_seconds(),
                "error": execution_info["error"]
            }
        }

    async def _execute_step(self, step: WorkflowStep, context: WorkflowContext,
                           agent_factory: Callable = None) -> Dict[str, Any]:
        """Execute a single workflow step"""
        try:
            # Get or create agent
            agent = None
            if agent_factory:
                agent = agent_factory(step.agent_type)
            else:
                # Try to get from registry
                agent = self.agent_registry.get_agent(step.agent_type)
            
            if not agent:
                return {
                    "success": False,
                    "error": f"Agent type {step.agent_type} not available"
                }
            
            # Prepare task data
            task_data = {
                "action": step.action,
                "step_id": step.step_id,
                "workflow_id": context.workflow_id,
                "config": step.config,
                "context_data": context.data.copy()
            }
            
            # Execute task
            response = await agent.execute_task(task_data)
            
            if response.success:
                return {
                    "success": True,
                    "data": response.data,
                    "execution_time": response.execution_time
                }
            else:
                return {
                    "success": False,
                    "error": response.error or "Unknown error"
                }
        
        except Exception as e:
            return {
                "success": False,
                "error": f"Step execution failed: {str(e)}"
            }

    def get_execution_history(self, execution_id: str = None) -> Dict[str, Any]:
        """Get execution history"""
        if execution_id:
            return self.execution_history.get(execution_id, {})
        return self.execution_history


class WorkflowManager:
    """Manages workflow definitions and execution"""

    def __init__(self, agent_registry: BaseAgent):
        self.workflows: Dict[str, WorkflowDefinition] = {}
        self.executor = WorkflowExecutor(agent_registry)
        self.running_executions: Dict[str, Dict[str, Any]] = {}

    def create_workflow(self, workflow_id: str, name: str, description: str = "") -> WorkflowDefinition:
        """Create a new workflow"""
        workflow = WorkflowDefinition(workflow_id, name, description)
        self.workflows[workflow_id] = workflow
        return workflow

    def get_workflow(self, workflow_id: str) -> Optional[WorkflowDefinition]:
        """Get workflow by ID"""
        return self.workflows.get(workflow_id)

    def list_workflows(self) -> List[str]:
        """List all workflow IDs"""
        return list(self.workflows.keys())

    async def execute_workflow(self, workflow_id: str, initial_data: Dict[str, Any] = None,
                             agent_factory: Callable = None) -> Dict[str, Any]:
        """Execute a workflow"""
        workflow = self.get_workflow(workflow_id)
        if not workflow:
            raise ValueError(f"Workflow {workflow_id} not found")
        
        # Create context
        context = WorkflowContext()
        if initial_data:
            for key, value in initial_data.items():
                context.set_data(key, value)
        
        # Execute workflow
        result = await self.executor.execute_workflow(workflow, context, agent_factory)
        
        # Store running execution
        self.running_executions[result["execution_id"]] = {
            "workflow_id": workflow_id,
            "start_time": context.start_time,
            "status": result["status"]
        }
        
        return result

    def get_execution_status(self, execution_id: str) -> Optional[Dict[str, Any]]:
        """Get execution status"""
        return self.running_executions.get(execution_id)

    def cleanup_completed_executions(self, max_age_hours: int = 24) -> int:
        """Clean up old completed executions"""
        from datetime import timedelta
        cutoff_time = datetime.now() - timedelta(hours=max_age_hours)
        
        to_remove = []
        for exec_id, info in self.running_executions.items():
            if info["status"] in ["completed", "failed", "error"]:
                # Check if we have more detailed timing info
                executor_info = self.executor.execution_history.get(exec_id)
                if executor_info and executor_info.get("end_time"):
                    if executor_info["end_time"] < cutoff_time:
                        to_remove.append(exec_id)
        
        for exec_id in to_remove:
            del self.running_executions[exec_id]
            # Also clean from executor history
            if exec_id in self.executor.execution_history:
                del self.executor.execution_history[exec_id]
        
        return len(to_remove)


class Orchestrator:
    """Main orchestrator class"""

    def __init__(self, agent_registry: BaseAgent):
        self.agent_registry = agent_registry
        self.workflow_manager = WorkflowManager(agent_registry)
        self.is_running = False

    async def start(self) -> bool:
        """Start the orchestrator"""
        try:
            # Initialize agent registry
            if hasattr(self.agent_registry, 'initialize'):
                await self.agent_registry.initialize()
            
            self.is_running = True
            return True
        except Exception as e:
            print(f"Failed to start orchestrator: {e}")
            return False

    async def stop(self) -> None:
        """Stop the orchestrator"""
        self.is_running = False
        # Cleanup agents
        if hasattr(self.agent_registry, 'cleanup'):
            await self.agent_registry.cleanup()

    async def create_and_execute_workflow(self, workflow_config: Dict[str, Any]) -> Dict[str, Any]:
        """Create and execute a workflow from configuration"""
        workflow_id = workflow_config["id"]
        name = workflow_config["name"]
        description = workflow_config.get("description", "")
        steps_config = workflow_config.get("steps", [])
        
        # Create workflow
        workflow = self.workflow_manager.create_workflow(workflow_id, name, description)
        
        # Add steps
        for step_config in steps_config:
            step = WorkflowStep(
                step_id=step_config["id"],
                agent_type=step_config["agent_type"],
                action=step_config["action"],
                config=step_config.get("config", {})
            )
            
            # Add dependencies
            for dep in step_config.get("dependencies", []):
                step.add_dependency(dep)
            
            workflow.add_step(step)
        
        # Set entry point
        if "entry_point" in workflow_config:
            workflow.set_entry_point(workflow_config["entry_point"])
        
        # Execute workflow
        return await self.workflow_manager.execute_workflow(
            workflow_id, 
            workflow_config.get("initial_data")
        )

    def get_status(self) -> Dict[str, Any]:
        """Get orchestrator status"""
        return {
            "is_running": self.is_running,
            "registered_agents": self.agent_registry.list_agents() if hasattr(self.agent_registry, 'list_agents') else [],
            "workflows_count": len(self.workflow_manager.workflows),
            "running_executions": len(self.workflow_manager.running_executions)
        }