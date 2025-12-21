"""Orchestrator: Coordinates agents and manages workflow execution."""

import asyncio
import logging
from typing import Any, Callable, Dict, List, Optional, Union
from datetime import datetime
from enum import Enum
from contextlib import asynccontextmanager

import structlog
from pydantic import BaseModel, Field

from .system_state import SystemState, SystemStatus, AgentStatus


class WorkflowStatus(Enum):
    """Workflow execution status."""
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"
    PAUSED = "paused"


class TaskStatus(Enum):
    """Individual task status."""
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class WorkflowTask(BaseModel):
    """Individual task in a workflow."""
    task_id: str = Field(description="Unique task identifier")
    agent_id: str = Field(description="Agent assigned to this task")
    action: str = Field(description="Action to perform")
    parameters: Dict[str, Any] = Field(default_factory=dict, description="Task parameters")
    status: TaskStatus = Field(default=TaskStatus.PENDING, description="Task status")
    created_at: datetime = Field(default_factory=datetime.utcnow, description="Creation timestamp")
    started_at: Optional[datetime] = Field(default=None, description="Start timestamp")
    completed_at: Optional[datetime] = Field(default=None, description="Completion timestamp")
    result: Optional[Any] = Field(default=None, description="Task result")
    error: Optional[str] = Field(default=None, description="Error message if failed")


class WorkflowDefinition(BaseModel):
    """Workflow definition containing tasks and dependencies."""
    workflow_id: str = Field(description="Unique workflow identifier")
    name: str = Field(description="Workflow name")
    description: str = Field(default="", description="Workflow description")
    tasks: List[WorkflowTask] = Field(default_factory=list, description="Workflow tasks")
    dependencies: Dict[str, List[str]] = Field(default_factory=dict, description="Task dependencies")
    created_at: datetime = Field(default_factory=datetime.utcnow, description="Creation timestamp")


class WorkflowExecution(BaseModel):
    """Active workflow execution."""
    workflow: WorkflowDefinition = Field(description="Workflow definition")
    status: WorkflowStatus = Field(default=WorkflowStatus.PENDING, description="Execution status")
    current_task: Optional[str] = Field(default=None, description="Currently executing task")
    started_at: datetime = Field(default_factory=datetime.utcnow, description="Start timestamp")
    completed_at: Optional[datetime] = Field(default=None, description="Completion timestamp")
    results: Dict[str, Any] = Field(default_factory=dict, description="Task results")
    error: Optional[str] = Field(default=None, description="Error message if failed")


class Orchestrator:
    """Orchestrates agent execution and workflow management."""

    def __init__(
        self,
        system_state: SystemState,
        max_concurrent_workflows: int = 10,
        max_concurrent_tasks_per_agent: int = 1,
    ) -> None:
        """Initialize the Orchestrator.
        
        Args:
            system_state: SystemState instance for coordination
            max_concurrent_workflows: Maximum concurrent workflows
            max_concurrent_tasks_per_agent: Maximum concurrent tasks per agent
        """
        self.system_state = system_state
        self.max_concurrent_workflows = max_concurrent_workflows
        self.max_concurrent_tasks_per_agent = max_concurrent_tasks_per_agent
        
        self.logger = structlog.get_logger(__name__)
        self._active_workflows: Dict[str, WorkflowExecution] = {}
        self._workflow_queues: Dict[str, asyncio.Queue] = {}
        self._task_handlers: Dict[str, Callable] = {}
        self._agent_queues: Dict[str, asyncio.Queue] = {}
        self._workflow_semaphore = asyncio.Semaphore(max_concurrent_workflows)
        self._agent_semaphores: Dict[str, asyncio.Semaphore] = {}

    async def start(self) -> None:
        """Start the orchestrator."""
        await self.system_state.set_system_status(SystemStatus.RUNNING)
        self.logger.info("Orchestrator started")

    async def stop(self) -> None:
        """Stop the orchestrator and cancel active workflows."""
        await self.system_state.set_system_status(SystemStatus.STOPPING)
        
        # Cancel all active workflows
        for workflow_id in list(self._active_workflows.keys()):
            await self.cancel_workflow(workflow_id)
        
        # Clear queues
        self._workflow_queues.clear()
        self._agent_queues.clear()
        self._agent_semaphores.clear()
        
        await self.system_state.set_system_status(SystemStatus.STOPPED)
        self.logger.info("Orchestrator stopped")

    async def register_agent(
        self,
        agent_id: str,
        task_handler: Callable,
        max_concurrent_tasks: Optional[int] = None,
    ) -> None:
        """Register an agent with the orchestrator.
        
        Args:
            agent_id: Unique agent identifier
            task_handler: Function to handle agent tasks
            max_concurrent_tasks: Maximum concurrent tasks for this agent
        """
        max_tasks = max_concurrent_tasks or self.max_concurrent_tasks_per_agent
        self._agent_semaphores[agent_id] = asyncio.Semaphore(max_tasks)
        self._task_handlers[agent_id] = task_handler
        self._agent_queues[agent_id] = asyncio.Queue()
        
        # Register in system state
        await self.system_state.register_agent(
            agent_id=agent_id,
            status=AgentStatus.IDLE,
            metadata={
                "max_concurrent_tasks": max_tasks,
                "registered_at": datetime.utcnow().isoformat(),
            }
        )
        
        # Start agent worker
        asyncio.create_task(self._agent_worker(agent_id))
        
        self.logger.info("Agent registered", agent_id=agent_id, max_tasks=max_tasks)

    async def create_workflow(
        self,
        workflow_definition: WorkflowDefinition,
    ) -> str:
        """Create a new workflow.
        
        Args:
            workflow_definition: Workflow definition
            
        Returns:
            Workflow execution ID
        """
        workflow_execution = WorkflowExecution(workflow=workflow_definition)
        workflow_id = workflow_execution.workflow.workflow_id
        
        self._active_workflows[workflow_id] = workflow_execution
        self._workflow_queues[workflow_id] = asyncio.Queue()
        
        # Add workflow to queue
        await self._workflow_queues[workflow_id].put(workflow_execution)
        
        # Start workflow execution
        asyncio.create_task(self._execute_workflow(workflow_id))
        
        self.logger.info("Workflow created", workflow_id=workflow_id, tasks=len(workflow_definition.tasks))
        return workflow_id

    async def get_workflow_status(self, workflow_id: str) -> Optional[WorkflowExecution]:
        """Get workflow execution status.
        
        Args:
            workflow_id: Workflow ID
            
        Returns:
            Workflow execution info or None if not found
        """
        return self._active_workflows.get(workflow_id)

    async def cancel_workflow(self, workflow_id: str) -> bool:
        """Cancel a workflow execution.
        
        Args:
            workflow_id: Workflow ID
            
        Returns:
            True if workflow was cancelled, False if not found
        """
        workflow = self._active_workflows.get(workflow_id)
        if not workflow:
            return False

        workflow.status = WorkflowStatus.CANCELLED
        workflow.completed_at = datetime.utcnow()
        
        # Cancel any pending tasks
        for task in workflow.workflow.tasks:
            if task.status == TaskStatus.PENDING:
                task.status = TaskStatus.CANCELLED
                task.completed_at = datetime.utcnow()
        
        self.logger.info("Workflow cancelled", workflow_id=workflow_id)
        return True

    async def pause_workflow(self, workflow_id: str) -> bool:
        """Pause a workflow execution.
        
        Args:
            workflow_id: Workflow ID
            
        Returns:
            True if workflow was paused, False if not found
        """
        workflow = self._active_workflows.get(workflow_id)
        if not workflow:
            return False

        workflow.status = WorkflowStatus.PAUSED
        self.logger.info("Workflow paused", workflow_id=workflow_id)
        return True

    async def resume_workflow(self, workflow_id: str) -> bool:
        """Resume a paused workflow.
        
        Args:
            workflow_id: Workflow ID
            
        Returns:
            True if workflow was resumed, False if not found
        """
        workflow = self._active_workflows.get(workflow_id)
        if not workflow or workflow.status != WorkflowStatus.PAUSED:
            return False

        workflow.status = WorkflowStatus.RUNNING
        asyncio.create_task(self._execute_workflow(workflow_id))
        self.logger.info("Workflow resumed", workflow_id=workflow_id)
        return True

    async def get_agent_status(self, agent_id: str) -> Optional[AgentStatus]:
        """Get agent status.
        
        Args:
            agent_id: Agent identifier
            
        Returns:
            Agent status or None if not found
        """
        return await self.system_state.get_agent_status(agent_id)

    async def get_all_agents(self) -> Dict[str, AgentStatus]:
        """Get status of all registered agents.
        
        Returns:
            Dictionary of agent statuses
        """
        return await self.system_state.get_all_agents()

    async def get_system_stats(self) -> Dict[str, Any]:
        """Get orchestrator statistics.
        
        Returns:
            Dictionary containing orchestrator statistics
        """
        workflow_stats = {}
        for workflow_id, workflow in self._active_workflows.items():
            workflow_stats[workflow_id] = {
                "status": workflow.status.value,
                "current_task": workflow.current_task,
                "total_tasks": len(workflow.workflow.tasks),
                "completed_tasks": len([t for t in workflow.workflow.tasks if t.status == TaskStatus.COMPLETED]),
            }

        return {
            "active_workflows": len(self._active_workflows),
            "registered_agents": len(self._agent_semaphores),
            "workflow_details": workflow_stats,
            "system_state": await self.system_state.get_system_stats(),
        }

    # Internal methods

    async def _execute_workflow(self, workflow_id: str) -> None:
        """Execute a workflow.
        
        Args:
            workflow_id: Workflow ID
        """
        async with self._workflow_semaphore:
            workflow = self._active_workflows.get(workflow_id)
            if not workflow:
                return

            try:
                workflow.status = WorkflowStatus.RUNNING
                await self.system_state.set_context(f"workflow:{workflow_id}:status", "running")

                # Process tasks in dependency order
                completed_tasks = set()
                remaining_tasks = {
                    task.task_id: task
                    for task in workflow.workflow.tasks
                    if task.status == TaskStatus.PENDING
                }

                while remaining_tasks:
                    # Find tasks that can be executed (dependencies satisfied)
                    executable_tasks = []
                    for task_id, task in remaining_tasks.items():
                        dependencies = workflow.workflow.dependencies.get(task_id, [])
                        if all(dep in completed_tasks for dep in dependencies):
                            executable_tasks.append(task)

                    if not executable_tasks:
                        # No executable tasks, workflow is stuck
                        workflow.status = WorkflowStatus.FAILED
                        workflow.error = "Workflow has circular dependencies or unsatisfied dependencies"
                        break

                    # Execute tasks concurrently (respecting agent limits)
                    task_futures = []
                    for task in executable_tasks:
                        future = asyncio.create_task(self._execute_task(workflow_id, task))
                        task_futures.append((task, future))

                    # Wait for tasks to complete
                    for task, future in task_futures:
                        try:
                            await future
                            completed_tasks.add(task.task_id)
                            remaining_tasks.pop(task.task_id, None)
                        except Exception as e:
                            workflow.status = WorkflowStatus.FAILED
                            workflow.error = f"Task {task.task_id} failed: {str(e)}"
                            self.logger.error("Task execution failed", task_id=task.task_id, error=str(e))
                            break

                    if workflow.status == WorkflowStatus.FAILED:
                        break

                if workflow.status == WorkflowStatus.RUNNING:
                    workflow.status = WorkflowStatus.COMPLETED
                    workflow.completed_at = datetime.utcnow()
                    await self.system_state.set_context(f"workflow:{workflow_id}:status", "completed")

            except Exception as e:
                workflow.status = WorkflowStatus.FAILED
                workflow.error = str(e)
                self.logger.error("Workflow execution failed", workflow_id=workflow_id, error=str(e))

            finally:
                await self.system_state.set_context(f"workflow:{workflow_id}:status", workflow.status.value)

    async def _execute_task(self, workflow_id: str, task: WorkflowTask) -> None:
        """Execute a single task.
        
        Args:
            workflow_id: Workflow ID
            task: Task to execute
        """
        workflow = self._active_workflows.get(workflow_id)
        if not workflow:
            return

        try:
            task.status = TaskStatus.RUNNING
            task.started_at = datetime.utcnow()
            workflow.current_task = task.task_id

            # Update agent status
            await self.system_state.update_agent_status(
                task.agent_id,
                AgentStatus.BUSY,
                metadata={"current_task": task.task_id}
            )

            # Get agent semaphore and handler
            agent_semaphore = self._agent_semaphores.get(task.agent_id)
            task_handler = self._task_handlers.get(task.agent_id)

            if not agent_semaphore or not task_handler:
                raise ValueError(f"Agent {task.agent_id} not registered or handler missing")

            async with agent_semaphore:
                # Execute task
                result = await task_handler(task.action, task.parameters)
                task.result = result
                task.status = TaskStatus.COMPLETED
                task.completed_at = datetime.utcnow()

                # Store result in workflow
                workflow.results[task.task_id] = result

                self.logger.info(
                    "Task completed",
                    workflow_id=workflow_id,
                    task_id=task.task_id,
                    agent_id=task.agent_id
                )

        except Exception as e:
            task.status = TaskStatus.FAILED
            task.error = str(e)
            task.completed_at = datetime.utcnow()
            self.logger.error(
                "Task execution failed",
                workflow_id=workflow_id,
                task_id=task.task_id,
                agent_id=task.agent_id,
                error=str(e)
            )

        finally:
            # Update agent status back to idle
            await self.system_state.update_agent_status(task.agent_id, AgentStatus.IDLE)
            if workflow.current_task == task.task_id:
                workflow.current_task = None

    async def _agent_worker(self, agent_id: str) -> None:
        """Worker function for an agent.
        
        Args:
            agent_id: Agent identifier
        """
        agent_queue = self._agent_queues.get(agent_id)
        if not agent_queue:
            return

        while True:
            try:
                # Get next task for this agent
                task = await agent_queue.get()
                
                # Execute task logic here if needed
                # This is a placeholder for more complex agent communication
                
                agent_queue.task_done()
                
            except asyncio.CancelledError:
                break
            except Exception as e:
                self.logger.error("Agent worker error", agent_id=agent_id, error=str(e))

    @asynccontextmanager
    async def workflow_context(self, workflow_id: str):
        """Context manager for workflow execution.
        
        Args:
            workflow_id: Workflow ID
        """
        workflow = self._active_workflows.get(workflow_id)
        if not workflow:
            raise ValueError(f"Workflow {workflow_id} not found")

        try:
            yield workflow
        except Exception as e:
            workflow.status = WorkflowStatus.FAILED
            workflow.error = str(e)
            self.logger.error("Workflow context error", workflow_id=workflow_id, error=str(e))
            raise