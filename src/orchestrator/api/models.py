"""
Pydantic models for API request/response validation
"""
from pydantic import BaseModel, Field
from typing import Dict, Any, Optional, List
from datetime import datetime
from enum import Enum


class AgentType(str, Enum):
    MOCK = "mock"
    ANALYSIS = "analysis"
    GENERATION = "generation"
    VALIDATION = "validation"
    COORDINATOR = "coordinator"


class AgentStatus(str, Enum):
    IDLE = "idle"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    TIMEOUT = "timeout"


class WorkflowStatus(str, Enum):
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


# Agent Models
class AgentCreateRequest(BaseModel):
    agent_type: AgentType
    agent_id: Optional[str] = None
    config: Optional[Dict[str, Any]] = None


class AgentResponseModel(BaseModel):
    agent_id: str
    agent_type: str
    status: str
    success: bool
    message: str
    config: Optional[Dict[str, Any]] = None


class AgentDetailResponse(BaseModel):
    agent_id: str
    agent_type: str
    status: str
    config: Dict[str, Any]
    created_at: datetime


# Workflow Models
class WorkflowStepCreate(BaseModel):
    id: str
    agent_type: str
    action: str
    config: Optional[Dict[str, Any]] = None
    dependencies: List[str] = Field(default_factory=list)


class WorkflowCreateRequest(BaseModel):
    workflow_id: str
    name: str
    description: Optional[str] = ""
    steps: List[WorkflowStepCreate]
    entry_point: Optional[str] = None


class WorkflowExecuteRequest(BaseModel):
    initial_data: Optional[Dict[str, Any]] = None
    config: Optional[Dict[str, Any]] = None


class WorkflowStepExecution(BaseModel):
    step_id: str
    agent_type: str
    status: str
    start_time: datetime
    end_time: Optional[datetime] = None
    result: Optional[Dict[str, Any]] = None
    error: Optional[str] = None


class WorkflowExecutionResponse(BaseModel):
    execution_id: str
    workflow_id: str
    status: str
    start_time: datetime
    end_time: Optional[datetime] = None
    steps: List[WorkflowStepExecution]
    context: Dict[str, Any]
    error: Optional[str] = None


class WorkflowResponse(BaseModel):
    workflow_id: str
    name: str
    description: str
    steps: List[str]
    entry_point: Optional[str] = None
    created_at: datetime


# SharedMemory Models
class MemoryStoreRequest(BaseModel):
    key: str
    value: Any
    namespace: str = "default"
    store_name: str = "default"
    ttl: Optional[int] = None
    metadata: Optional[Dict[str, Any]] = None


class MemoryRetrieveRequest(BaseModel):
    key: str
    namespace: str = "default"
    store_name: str = "default"


class MemoryEntryResponse(BaseModel):
    id: str
    key: str
    value: Any
    namespace: str
    created_at: datetime
    updated_at: datetime
    ttl: Optional[int] = None
    metadata: Optional[Dict[str, Any]] = None


class MemoryStatsResponse(BaseModel):
    total_entries: int
    namespace_counts: Dict[str, int]
    total_size_bytes: int
    database_path: Optional[str] = None
    connection_string: Optional[str] = None


# System Models
class HealthResponse(BaseModel):
    status: str
    timestamp: str
    version: str
    details: Optional[Dict[str, Any]] = None


class StatusResponse(BaseModel):
    status: str
    orchestrator_running: bool
    registered_agents: int
    workflows_count: int
    running_executions: int = 0
    uptime_seconds: Optional[float] = None


# WebSocket Models
class WebSocketEvent(BaseModel):
    type: str
    timestamp: str
    data: Dict[str, Any]
    source: Optional[str] = None


class WebSocketMessage(BaseModel):
    action: str
    data: Dict[str, Any]
    correlation_id: Optional[str] = None


# Error Models
class ErrorResponse(BaseModel):
    error: str
    message: str
    details: Optional[Dict[str, Any]] = None
    timestamp: str


# Configuration Models
class DatabaseConfig(BaseModel):
    type: str  # sqlite, postgresql
    path: Optional[str] = None  # for sqlite
    connection_string: Optional[str] = None  # for postgresql
    pool_size: int = 10
    max_overflow: int = 20


class AgentConfig(BaseModel):
    agent_type: str
    config: Dict[str, Any]
    enabled: bool = True


class SystemConfig(BaseModel):
    database: DatabaseConfig
    agents: List[AgentConfig]
    shared_memory_stores: Dict[str, Dict[str, Any]]
    workflow_timeout: int = 300  # seconds
    agent_timeout: int = 30  # seconds