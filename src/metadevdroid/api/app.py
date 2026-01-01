"""Main FastAPI application factory."""

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from contextlib import asynccontextmanager
import asyncio

from metadevdroid.core.config import get_config as get_settings, load_config
from metadevdroid.core.logging import setup_logging, get_logger
from metadevdroid.agents.code_agent import CodeAgent
from metadevdroid.agents.dev_assistant_agent import DevAssistantAgent
from metadevdroid.ui.web_ui import create_web_app

logger = get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Manage application lifespan events."""
    # Startup
    logger.info("Starting MetaDevDroid application")
    
    # Initialize agents
    app.state.code_agent = CodeAgent()
    app.state.dev_agent = DevAssistantAgent()
    
    yield
    
    # Shutdown
    logger.info("Shutting down MetaDevDroid application")
    
    # Cleanup agents
    await app.state.code_agent.close()
    await app.state.dev_agent.close()


def create_app() -> FastAPI:
    """Create and configure the FastAPI application."""
    settings = get_settings()
    
    # Setup logging
    setup_logging()

    app = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        debug=settings.debug,
        lifespan=lifespan,
    )

    # Include web UI routes
    web_app = create_web_app()
    
    # Mount web UI routes
    app.mount("/", web_app, name="web_ui")

    @app.get("/health")
    def health_check() -> dict:
        """Health check endpoint."""
        return {
            "status": "ok",
            "service": settings.app_name,
            "version": settings.app_version,
            "environment": settings.environment
        }

    @app.get("/")
    def root() -> dict:
        """Root endpoint."""
        return {
            "message": f"Welcome to {settings.app_name}",
            "version": settings.app_version,
            "docs": "/docs",
            "ui": "/web_ui/" if hasattr(app, 'state') else "UI not available during startup"
        }

    @app.get("/api/agents")
    def list_agents() -> dict:
        """Get list of available agents."""
        try:
            agents_info = [
                app.state.code_agent.get_info(),
                app.state.dev_agent.get_info()
            ]
            return {"agents": agents_info}
        except AttributeError:
            raise HTTPException(status_code=503, detail="Agents not initialized")

    @app.post("/api/agent/{agent_id}/execute")
    async def execute_agent(agent_id: str, request: Request) -> dict:
        """Execute an agent with a query."""
        try:
            data = await request.json()
            query = data.get("query", "")
            session_id = data.get("session_id")
            
            if not query:
                raise HTTPException(status_code=400, detail="Query is required")
            
            # Route to appropriate agent
            if agent_id == "code" or agent_id == "code_agent":
                agent = app.state.code_agent
            elif agent_id == "dev" or agent_id == "dev_assistant":
                agent = app.state.dev_agent
            else:
                raise HTTPException(status_code=404, detail=f"Agent {agent_id} not found")
            
            result = await agent.execute(query, session_id)
            return result
            
        except AttributeError:
            raise HTTPException(status_code=503, detail="Agents not initialized")
        except Exception as e:
            logger.error(f"Agent execution error: {e}")
            raise HTTPException(status_code=500, detail=str(e))

    @app.get("/api/agent/{agent_id}/memory")
    async def get_agent_memory(agent_id: str, session_id: str) -> dict:
        """Get agent memory information."""
        try:
            if agent_id == "code" or agent_id == "code_agent":
                agent = app.state.code_agent
            elif agent_id == "dev" or agent_id == "dev_assistant":
                agent = app.state.dev_agent
            else:
                raise HTTPException(status_code=404, detail=f"Agent {agent_id} not found")
            
            memory_summary = await agent.get_memory_summary(session_id)
            return memory_summary
            
        except AttributeError:
            raise HTTPException(status_code=503, detail="Agents not initialized")
        except Exception as e:
            logger.error(f"Agent memory error: {e}")
            raise HTTPException(status_code=500, detail=str(e))

    @app.delete("/api/agent/{agent_id}/memory")
    async def clear_agent_memory(agent_id: str, session_id: str | None = None) -> dict:
        """Clear agent memory."""
        try:
            if agent_id == "code" or agent_id == "code_agent":
                agent = app.state.code_agent
            elif agent_id == "dev" or agent_id == "dev_assistant":
                agent = app.state.dev_agent
            else:
                raise HTTPException(status_code=404, detail=f"Agent {agent_id} not found")
            
            await agent.clear_memory(session_id)
            return {
                "message": f"Memory cleared for agent {agent_id}",
                "session_id": session_id or "all sessions"
            }
            
        except AttributeError:
            raise HTTPException(status_code=503, detail="Agents not initialized")
        except Exception as e:
            logger.error(f"Agent memory clear error: {e}")
            raise HTTPException(status_code=500, detail=str(e))

    @app.get("/api/config")
    def get_config() -> dict:
        """Get current configuration (non-sensitive values only)."""
        return {
            "app_name": settings.app_name,
            "app_version": settings.app_version,
            "environment": settings.environment,
            "debug": settings.debug,
            "ollama_model": settings.ollama_model,
            "ollama_base_url": settings.ollama_base_url,
            "log_level": settings.log_level
        }

    return app
