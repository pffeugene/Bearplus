"""Bootstrap: Initializes and manages the core runtime components."""

import asyncio
import logging
from typing import Optional, Dict, Any
from contextlib import asynccontextmanager

import structlog
from pydantic import BaseModel

from .system_state import SystemState, SystemStatus
from .orchestrator import Orchestrator, WorkflowDefinition, WorkflowTask
from ..config import get_settings


class RuntimeConfig(BaseModel):
    """Runtime configuration."""
    enable_redis: bool = True
    max_concurrent_workflows: int = 10
    max_concurrent_tasks_per_agent: int = 1
    auto_register_agents: bool = False
    bootstrap_agents: Dict[str, str] = {}  # agent_id -> handler_module


class CoreRuntime:
    """Core runtime manager for MetaDevDroid."""

    def __init__(self, config: Optional[RuntimeConfig] = None) -> None:
        """Initialize the core runtime.
        
        Args:
            config: Runtime configuration
        """
        self.config = config or RuntimeConfig()
        self.settings = get_settings()
        self.logger = structlog.get_logger(__name__)
        
        self._system_state: Optional[SystemState] = None
        self._orchestrator: Optional[Orchestrator] = None
        self._is_running = False

    async def start(self) -> None:
        """Start the core runtime."""
        if self._is_running:
            self.logger.warning("Core runtime is already running")
            return

        try:
            self.logger.info("Starting core runtime...")
            
            # Initialize SystemState
            self._system_state = SystemState(
                redis_url=self.settings.redis_url,
                namespace="metadevdroid:system",
            )
            
            if self.config.enable_redis:
                await self._system_state.connect()
            
            await self._system_state.set_system_status(SystemStatus.RUNNING)

            # Initialize Orchestrator
            self._orchestrator = Orchestrator(
                system_state=self._system_state,
                max_concurrent_workflows=self.config.max_concurrent_workflows,
                max_concurrent_tasks_per_agent=self.config.max_concurrent_tasks_per_agent,
            )
            
            await self._orchestrator.start()

            # Auto-register agents if configured
            if self.config.auto_register_agents:
                await self._register_bootstrap_agents()

            self._is_running = True
            self.logger.info("Core runtime started successfully")

        except Exception as e:
            self.logger.error("Failed to start core runtime", error=str(e))
            await self.stop()  # Clean up on failure
            raise

    async def stop(self) -> None:
        """Stop the core runtime."""
        if not self._is_running:
            return

        try:
            self.logger.info("Stopping core runtime...")
            
            # Stop orchestrator
            if self._orchestrator:
                await self._orchestrator.stop()
                self._orchestrator = None

            # Stop system state
            if self._system_state:
                await self._system_state.set_system_status(SystemStatus.STOPPED)
                await self._system_state.disconnect()
                self._system_state = None

            self._is_running = False
            self.logger.info("Core runtime stopped")

        except Exception as e:
            self.logger.error("Error stopping core runtime", error=str(e))
            raise

    async def restart(self) -> None:
        """Restart the core runtime."""
        self.logger.info("Restarting core runtime...")
        await self.stop()
        await asyncio.sleep(1)  # Brief pause
        await self.start()

    @property
    def system_state(self) -> SystemState:
        """Get the system state instance."""
        if not self._system_state:
            raise RuntimeError("Core runtime not started. Call start() first.")
        return self._system_state

    @property
    def orchestrator(self) -> Orchestrator:
        """Get the orchestrator instance."""
        if not self._orchestrator:
            raise RuntimeError("Core runtime not started. Call start() first.")
        return self._orchestrator

    @property
    def is_running(self) -> bool:
        """Check if core runtime is running."""
        return self._is_running

    async def health_check(self) -> Dict[str, Any]:
        """Perform runtime health check.
        
        Returns:
            Health check results
        """
        if not self._is_running:
            return {
                "status": "unhealthy",
                "reason": "runtime_not_started",
                "timestamp": None,
            }

        health = await self.system_state.health_check()
        
        # Add orchestrator health
        orchestrator_stats = await self.orchestrator.get_system_stats()
        
        return {
            "status": "healthy",
            "system_state": health,
            "orchestrator": {
                "status": "healthy",
                "active_workflows": orchestrator_stats["active_workflows"],
                "registered_agents": orchestrator_stats["registered_agents"],
            },
            "runtime_config": {
                "max_concurrent_workflows": self.config.max_concurrent_workflows,
                "max_concurrent_tasks_per_agent": self.config.max_concurrent_tasks_per_agent,
                "enable_redis": self.config.enable_redis,
            },
            "timestamp": health.get("timestamp"),
        }

    async def create_simple_workflow(
        self,
        name: str,
        tasks: list[tuple[str, str, Dict[str, Any]]],  # (task_id, agent_id, parameters)
        description: str = "",
    ) -> str:
        """Create a simple workflow with basic tasks.
        
        Args:
            name: Workflow name
            tasks: List of (task_id, agent_id, parameters) tuples
            description: Workflow description
            
        Returns:
            Workflow execution ID
        """
        workflow_id = f"{name}_{hash(str(tasks)) % 10000}"
        
        workflow_definition = WorkflowDefinition(
            workflow_id=workflow_id,
            name=name,
            description=description,
            tasks=[
                WorkflowTask(
                    task_id=task_id,
                    agent_id=agent_id,
                    action="execute",
                    parameters=parameters,
                )
                for task_id, agent_id, parameters in tasks
            ],
        )
        
        execution_id = await self.orchestrator.create_workflow(workflow_definition)
        return execution_id

    async def _register_bootstrap_agents(self) -> None:
        """Register bootstrap agents from configuration."""
        for agent_id, handler_module in self.config.bootstrap_agents.items():
            try:
                # Import handler module dynamically
                import importlib
                module = importlib.import_module(handler_module)
                handler = getattr(module, "handle_task", None)
                
                if handler:
                    await self._orchestrator.register_agent(agent_id, handler)
                    self.logger.info("Bootstrap agent registered", agent_id=agent_id, module=handler_module)
                else:
                    self.logger.warning(
                        "Bootstrap agent handler not found",
                        agent_id=agent_id,
                        module=handler_module,
                        expected_function="handle_task",
                    )
                    
            except ImportError as e:
                self.logger.error(
                    "Failed to import bootstrap agent module",
                    agent_id=agent_id,
                    module=handler_module,
                    error=str(e),
                )
            except Exception as e:
                self.logger.error(
                    "Failed to register bootstrap agent",
                    agent_id=agent_id,
                    error=str(e),
                )

    # Context manager support
    
    @asynccontextmanager
    async def lifespan(self):
        """Context manager for runtime lifespan."""
        try:
            await self.start()
            yield self
        finally:
            await self.stop()


# Global runtime instance
_global_runtime: Optional[CoreRuntime] = None


def get_global_runtime() -> Optional[CoreRuntime]:
    """Get the global runtime instance.
    
    Returns:
        Global runtime instance or None
    """
    return _global_runtime


def set_global_runtime(runtime: CoreRuntime) -> None:
    """Set the global runtime instance.
    
    Args:
        runtime: Runtime instance to set as global
    """
    global _global_runtime
    _global_runtime = runtime


def create_core_runtime(config: Optional[RuntimeConfig] = None) -> CoreRuntime:
    """Create a new core runtime instance.
    
    Args:
        config: Runtime configuration
        
    Returns:
        New core runtime instance
    """
    return CoreRuntime(config=config)


async def bootstrap_core_runtime(
    config: Optional[RuntimeConfig] = None,
) -> CoreRuntime:
    """Bootstrap the core runtime with default configuration.
    
    Args:
        config: Optional runtime configuration
        
    Returns:
        Started core runtime instance
    """
    runtime = create_core_runtime(config)
    await runtime.start()
    set_global_runtime(runtime)
    return runtime