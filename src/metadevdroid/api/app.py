"""Main FastAPI application factory."""

from contextlib import asynccontextmanager
from typing import AsyncGenerator

from fastapi import FastAPI, HTTPException

from metadevdroid.config import get_settings
from metadevdroid.core import (
    bootstrap_core_runtime,
    CoreRuntime,
    get_global_runtime,
    RuntimeConfig,
)
from metadevdroid.agents.test_agents import TEST_AGENTS, get_test_agent_handler


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """Manage application lifespan events."""
    # Startup
    runtime_config = RuntimeConfig(
        enable_redis=True,
        max_concurrent_workflows=10,
        max_concurrent_tasks_per_agent=2,
        auto_register_agents=False,
    )
    
    runtime = await bootstrap_core_runtime(runtime_config)
    app.state.runtime = runtime
    
    # Register test agents
    for agent_id, handler in TEST_AGENTS.items():
        await runtime.orchestrator.register_agent(agent_id, handler)
    
    yield
    
    # Shutdown
    runtime = get_global_runtime()
    if runtime:
        await runtime.stop()


def create_app() -> FastAPI:
    """Create and configure the FastAPI application."""
    settings = get_settings()

    app = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        debug=settings.debug,
        lifespan=lifespan,
    )

    @app.get("/health")
    async def health_check() -> dict:
        """Health check endpoint."""
        runtime = get_global_runtime()
        if runtime and runtime.is_running:
            health = await runtime.health_check()
            return {
                "status": "ok",
                "runtime": health,
            }
        return {"status": "ok", "runtime": "not_started"}

    @app.get("/")
    async def root() -> dict:
        """Root endpoint."""
        return {"message": f"Welcome to {settings.app_name}"}

    @app.get("/runtime/health")
    async def runtime_health() -> dict:
        """Runtime health check endpoint."""
        runtime = get_global_runtime()
        if not runtime or not runtime.is_running:
            raise HTTPException(status_code=503, detail="Runtime not started")
        
        health = await runtime.health_check()
        return health

    @app.get("/runtime/status")
    async def runtime_status() -> dict:
        """Runtime status endpoint."""
        runtime = get_global_runtime()
        if not runtime or not runtime.is_running:
            raise HTTPException(status_code=503, detail="Runtime not started")
        
        return {
            "is_running": runtime.is_running,
            "system_state": "healthy",
            "orchestrator": {
                "active_workflows": len(runtime.orchestrator._active_workflows),
                "registered_agents": len(runtime.orchestrator._agent_semaphores),
            }
        }

    @app.get("/runtime/agents")
    async def list_agents() -> dict:
        """List all registered agents."""
        runtime = get_global_runtime()
        if not runtime or not runtime.is_running:
            raise HTTPException(status_code=503, detail="Runtime not started")
        
        agents = await runtime.orchestrator.get_all_agents()
        return {"agents": {agent_id: status.value for agent_id, status in agents.items()}}

    @app.get("/runtime/workflows")
    async def list_workflows() -> dict:
        """List active workflows."""
        runtime = get_global_runtime()
        if not runtime or not runtime.is_running:
            raise HTTPException(status_code=503, detail="Runtime not started")
        
        workflows = []
        for workflow_id, workflow in runtime.orchestrator._active_workflows.items():
            workflows.append({
                "workflow_id": workflow_id,
                "name": workflow.workflow.name,
                "status": workflow.status.value,
                "current_task": workflow.current_task,
                "total_tasks": len(workflow.workflow.tasks),
                "started_at": workflow.started_at.isoformat() if workflow.started_at else None,
                "completed_at": workflow.completed_at.isoformat() if workflow.completed_at else None,
            })
        
        return {"workflows": workflows}

    @app.post("/runtime/workflows/simple")
    async def create_simple_workflow(payload: dict) -> dict:
        """Create a simple workflow for testing."""
        runtime = get_global_runtime()
        if not runtime or not runtime.is_running:
            raise HTTPException(status_code=503, detail="Runtime not started")
        
        try:
            name = payload.get("name", "test_workflow")
            description = payload.get("description", "")
            tasks = payload.get("tasks", [])
            
            # Validate tasks format
            for task in tasks:
                if not isinstance(task, dict) or "task_id" not in task or "agent_id" not in task:
                    raise HTTPException(status_code=400, detail="Invalid task format")
            
            execution_id = await runtime.create_simple_workflow(
                name=name,
                tasks=tasks,
                description=description,
            )
            
            return {"workflow_id": execution_id, "status": "created"}
            
        except HTTPException:
            raise
        except Exception as e:
            raise HTTPException(status_code=400, detail=str(e))

    @app.post("/runtime/agents/register")
    async def register_agent(payload: dict) -> dict:
        """Register a new agent."""
        runtime = get_global_runtime()
        if not runtime or not runtime.is_running:
            raise HTTPException(status_code=503, detail="Runtime not started")
        
        try:
            agent_id = payload.get("agent_id")
            handler_module = payload.get("handler_module")
            handler_function = payload.get("handler_function", "handle_task")
            
            if not agent_id or not handler_module:
                raise HTTPException(status_code=400, detail="agent_id and handler_module are required")
            
            # Dynamically import the handler
            import importlib
            module = importlib.import_module(handler_module)
            handler = getattr(module, handler_function, None)
            
            if not handler:
                raise HTTPException(status_code=400, detail=f"Handler function {handler_function} not found in {handler_module}")
            
            await runtime.orchestrator.register_agent(agent_id, handler)
            
            return {"agent_id": agent_id, "status": "registered"}
            
        except HTTPException:
            raise
        except ImportError as e:
            raise HTTPException(status_code=400, detail=f"Failed to import module: {str(e)}")
        except Exception as e:
            raise HTTPException(status_code=400, detail=str(e))

    @app.get("/runtime/agents/{agent_id}/status")
    async def get_agent_status(agent_id: str) -> dict:
        """Get status of a specific agent."""
        runtime = get_global_runtime()
        if not runtime or not runtime.is_running:
            raise HTTPException(status_code=503, detail="Runtime not started")
        
        status = await runtime.orchestrator.get_agent_status(agent_id)
        if not status:
            raise HTTPException(status_code=404, detail=f"Agent {agent_id} not found")
        
        return {"agent_id": agent_id, "status": status.value}

    @app.get("/runtime/test/agents")
    async def list_test_agents() -> dict:
        """List available test agents."""
        return {
            "test_agents": list(TEST_AGENTS.keys()),
            "descriptions": {
                "test_agent": "General purpose test agent with echo, calculate, report, and delay actions",
                "hello_agent": "Simple greeting agent"
            },
            "examples": {
                "echo": {
                    "task_id": "echo_task",
                    "agent_id": "test_agent", 
                    "parameters": {"action": "echo", "message": "Hello World"}
                },
                "greet": {
                    "task_id": "greet_task",
                    "agent_id": "hello_agent",
                    "parameters": {"action": "greet", "name": "Alice", "greeting": "Hi"}
                }
            }
        }

    return app
