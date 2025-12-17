"""
FastAPI routes for the orchestrator
"""
from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from typing import Dict, Any, List, Optional
import asyncio
import json
import uuid
from datetime import datetime

from ..core.interfaces import AgentRegistry, AgentMessage, MessageType
from ..orchestrator import Orchestrator, WorkflowManager
from ..sharedmemory import SharedMemoryManager
from .models import (
    AgentCreateRequest, AgentResponseModel, WorkflowCreateRequest, 
    WorkflowExecuteRequest, MemoryStoreRequest, MemoryRetrieveRequest,
    HealthResponse, StatusResponse
)


# Global orchestrator instance (should be injected in real app)
orchestrator: Optional[Orchestrator] = None
shared_memory: Optional[SharedMemoryManager] = None


# Create the app instance
app = FastAPI(
    title="Agent Orchestrator API",
    description="Multi-agent orchestrator with SharedMemory persistence",
    version="0.1.0"
)

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# Agent Routes
@app.post("/agents/", response_model=AgentResponseModel)
async def create_agent(request: AgentCreateRequest):
    """Create a new agent"""
    try:
        if not orchestrator or not hasattr(orchestrator.agent_registry, 'register'):
            raise HTTPException(status_code=503, detail="Orchestrator not available")
        
        # Create agent using factory (simplified for API)
        from ..agents import AgentFactory
        agent = AgentFactory.create_agent(request.agent_type, request.agent_id, request.config)
        
        # Register with orchestrator
        orchestrator.agent_registry.register(agent)
        
        # Initialize agent
        await agent.initialize()
        
        return AgentResponseModel(
            agent_id=agent.agent_id,
            agent_type=request.agent_type,
            status=agent.get_status().value,
            success=True,
            message=f"Agent {agent.agent_id} created successfully"
        )
    
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/agents/", response_model=List[Dict[str, Any]])
async def list_agents():
    """List all registered agents"""
    try:
        if not orchestrator or not hasattr(orchestrator.agent_registry, 'list_agents'):
            raise HTTPException(status_code=503, detail="Orchestrator not available")
        
        agents = []
        for agent_id in orchestrator.agent_registry.list_agents():
            agent = orchestrator.agent_registry.get_agent(agent_id)
            if agent:
                agents.append({
                    "agent_id": agent.agent_id,
                    "status": agent.get_status().value,
                    "config": agent.config
                })
        
        return agents
    
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/agents/{agent_id}")
async def get_agent(agent_id: str):
    """Get agent details"""
    try:
        if not orchestrator:
            raise HTTPException(status_code=503, detail="Orchestrator not available")
        
        agent = orchestrator.agent_registry.get_agent(agent_id)
        if not agent:
            raise HTTPException(status_code=404, detail="Agent not found")
        
        return {
            "agent_id": agent.agent_id,
            "status": agent.get_status().value,
            "config": agent.config
        }
    
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.delete("/agents/{agent_id}")
async def delete_agent(agent_id: str):
    """Delete an agent"""
    try:
        if not orchestrator:
            raise HTTPException(status_code=503, detail="Orchestrator not available")
        
        agent = orchestrator.agent_registry.get_agent(agent_id)
        if not agent:
            raise HTTPException(status_code=404, detail="Agent not found")
        
        # Cleanup agent
        await agent.cleanup()
        
        # Unregister
        orchestrator.agent_registry.unregister(agent_id)
        
        return {"success": True, "message": f"Agent {agent_id} deleted"}
    
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# Workflow Routes
@app.post("/workflows/")
async def create_workflow(request: WorkflowCreateRequest):
    """Create a new workflow"""
    try:
        if not orchestrator:
            raise HTTPException(status_code=503, detail="Orchestrator not available")
        
        workflow = orchestrator.workflow_manager.create_workflow(
            request.workflow_id, 
            request.name, 
            request.description
        )
        
        return {
            "success": True,
            "workflow_id": workflow.workflow_id,
            "message": f"Workflow {workflow.workflow_id} created successfully"
        }
    
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/workflows/{workflow_id}/execute")
async def execute_workflow(workflow_id: str, request: WorkflowExecuteRequest):
    """Execute a workflow"""
    try:
        if not orchestrator:
            raise HTTPException(status_code=503, detail="Orchestrator not available")
        
        result = await orchestrator.workflow_manager.execute_workflow(
            workflow_id, 
            request.initial_data
        )
        
        return result
    
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/workflows/")
async def list_workflows():
    """List all workflows"""
    try:
        if not orchestrator:
            raise HTTPException(status_code=503, detail="Orchestrator not available")
        
        return {
            "workflows": orchestrator.workflow_manager.list_workflows()
        }
    
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/workflows/{workflow_id}")
async def get_workflow(workflow_id: str):
    """Get workflow details"""
    try:
        if not orchestrator:
            raise HTTPException(status_code=503, detail="Orchestrator not available")
        
        workflow = orchestrator.workflow_manager.get_workflow(workflow_id)
        if not workflow:
            raise HTTPException(status_code=404, detail="Workflow not found")
        
        return {
            "workflow_id": workflow.workflow_id,
            "name": workflow.name,
            "description": workflow.description,
            "steps": list(workflow.steps.keys()),
            "entry_point": workflow.entry_point,
            "created_at": workflow.created_at.isoformat()
        }
    
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# SharedMemory Routes
@app.post("/memory/store")
async def store_memory(request: MemoryStoreRequest):
    """Store data in shared memory"""
    try:
        if not shared_memory:
            raise HTTPException(status_code=503, detail="SharedMemory not available")
        
        store = shared_memory.get_store(request.store_name)
        if not store:
            raise HTTPException(status_code=404, detail=f"Store {request.store_name} not found")
        
        entry_id = await store.store(
            request.key, 
            request.value, 
            request.namespace, 
            request.ttl, 
            request.metadata
        )
        
        return {
            "success": True,
            "entry_id": entry_id,
            "message": f"Data stored with key {request.key}"
        }
    
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/memory/retrieve")
async def retrieve_memory(request: MemoryRetrieveRequest):
    """Retrieve data from shared memory"""
    try:
        if not shared_memory:
            raise HTTPException(status_code=503, detail="SharedMemory not available")
        
        store = shared_memory.get_store(request.store_name)
        if not store:
            raise HTTPException(status_code=404, detail=f"Store {request.store_name} not found")
        
        value = await store.retrieve(request.key, request.namespace)
        
        if value is None:
            raise HTTPException(status_code=404, detail="Key not found")
        
        return {
            "success": True,
            "key": request.key,
            "value": value
        }
    
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.delete("/memory/{store_name}/{key}")
async def delete_memory(store_name: str, key: str, namespace: str = "default"):
    """Delete data from shared memory"""
    try:
        if not shared_memory:
            raise HTTPException(status_code=503, detail="SharedMemory not available")
        
        store = shared_memory.get_store(store_name)
        if not store:
            raise HTTPException(status_code=404, detail=f"Store {store_name} not found")
        
        success = await store.delete(key, namespace)
        
        return {
            "success": success,
            "message": f"Key {key} deleted" if success else "Key not found"
        }
    
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/memory/{store_name}/stats")
async def get_memory_stats(store_name: str):
    """Get shared memory statistics"""
    try:
        if not shared_memory:
            raise HTTPException(status_code=503, detail="SharedMemory not available")
        
        store = shared_memory.get_store(store_name)
        if not store:
            raise HTTPException(status_code=404, detail=f"Store {store_name} not found")
        
        stats = await store.get_stats()
        
        return {
            "success": True,
            "store_name": store_name,
            "stats": stats
        }
    
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# WebSocket endpoint for real-time events
@app.websocket("/ws/events")
async def websocket_endpoint(websocket: WebSocket):
    """WebSocket endpoint for real-time events"""
    await websocket.accept()
    
    try:
        while True:
            # In a real implementation, this would send actual events
            # For now, just send a periodic heartbeat
            await asyncio.sleep(10)
            await websocket.send_json({
                "type": "heartbeat",
                "timestamp": datetime.now().isoformat(),
                "status": "alive"
            })
    
    except WebSocketDisconnect:
        pass


# System Routes
@app.get("/health", response_model=HealthResponse)
async def health_check():
    """Health check endpoint"""
    return HealthResponse(
        status="healthy",
        timestamp=datetime.now().isoformat(),
        version="0.1.0"
    )


@app.get("/status", response_model=StatusResponse)
async def get_status():
    """Get system status"""
    if not orchestrator:
        return StatusResponse(
            status="not_initialized",
            orchestrator_running=False,
            registered_agents=0,
            workflows_count=0
        )
    
    orchestrator_status = orchestrator.get_status()
    
    return StatusResponse(
        status="running" if orchestrator_status["is_running"] else "stopped",
        orchestrator_running=orchestrator_status["is_running"],
        registered_agents=len(orchestrator_status["registered_agents"]),
        workflows_count=orchestrator_status["workflows_count"]
    )


# Dependency injection functions
def set_orchestrator_instance(instance: Orchestrator):
    """Set orchestrator instance (for testing)"""
    global orchestrator
    orchestrator = instance


def set_shared_memory_instance(instance: SharedMemoryManager):
    """Set shared memory instance (for testing)"""
    global shared_memory
    shared_memory = instance