"""
FastAPI endpoints for MetaDevDroid Engineer Agent.
"""

import logging
import asyncio
from typing import Dict, List, Optional
from datetime import datetime
from uuid import uuid4

try:
    from fastapi import FastAPI, HTTPException, BackgroundTasks
    from pydantic import BaseModel, Field
    from pydantic.generics import GenericModel
    FASTAPI_AVAILABLE = True
except ImportError:
    FASTAPI_AVAILABLE = False
    
    # Mock classes for when FastAPI is not available
    class FastAPI:
        def __init__(self, **kwargs):
            self.routes = []
            
        def post(self, path, **kwargs):
            def decorator(func):
                self.routes.append(("POST", path, func))
                return func
            return decorator
            
        def get(self, path, **kwargs):
            def decorator(func):
                self.routes.append(("GET", path, func))
                return func
            return decorator
            
        def add_middleware(self, middleware_class, **kwargs):
            pass
            
        def exception_handler(self, exc_type):
            def decorator(func):
                return func
            return decorator
    
    class HTTPException(Exception):
        def __init__(self, status_code, detail):
            self.status_code = status_code
            self.detail = detail
            super().__init__(detail)
    
    class BackgroundTasks:
        def add_task(self, func, *args, **kwargs):
            pass
    
    class BaseModel:
        def __init__(self, **kwargs):
            for k, v in kwargs.items():
                setattr(self, k, v)
                
    class Field:
        def __init__(self, default=None, description=None, default_factory=None):
            self.default = default
            self.default_factory = default_factory
            self.description = description

def create_app(memory=None, llm_client=None):
    """Create and configure FastAPI application."""
    app = FastAPI(
        title="MetaDevDroid Engineer Agent API",
        description="API for generating and refactoring Kotlin/Java code modules",
        version="1.0.0"
    )
    
    # Return early if FastAPI is not available
    if not FASTAPI_AVAILABLE:
        logging.warning("FastAPI not available, returning mock app")
        return app
    
    # Import models only when FastAPI is available
    from ..models import (
        EngineerRequest, EngineerResponse, ArchitectOutput, DependencyManifest,
        LanguageType, TaskStatus, CodePatch
    )
    from ..orchestrator import Orchestrator
    from ..memory import SharedMemory
    
    # Global orchestrator instance
    orchestrator = None
    task_status_store: Dict[str, Any] = {}
    
    # Pydantic models for API requests/responses
    class DependencyManifestRequest(BaseModel):
        group_id: str = Field(..., description="Maven group ID")
        artifact_id: str = Field(..., description="Maven artifact ID")
        version: str = Field(..., description="Dependency version")
        scope: str = Field(default="implementation", description="Gradle scope")
        repository_url: Optional[str] = Field(None, description="Custom repository URL")
        is_kotlin: bool = Field(default=False, description="Whether this is a Kotlin-specific dependency")
        metadata: Dict = Field(default_factory=dict, description="Additional metadata")

    class ArchitectOutputRequest(BaseModel):
        module_specification: Dict = Field(..., description="Module specification from architect")
        design_patterns: List[str] = Field(default_factory=list, description="Design patterns to apply")
        architecture_decisions: List[str] = Field(default_factory=list, description="Architecture decisions")
        dependencies_needed: List[DependencyManifestRequest] = Field(default_factory=list, description="Required dependencies")
        code_structure: Dict = Field(default_factory=dict, description="Code structure specification")
        quality_requirements: Dict = Field(default_factory=dict, description="Quality requirements")

    class EngineerBuildRequest(BaseModel):
        architect_output: Optional[ArchitectOutputRequest] = Field(None, description="Output from architect agent")
        target_module: str = Field(..., description="Target module name")
        language_focus: str = Field(default="kotlin", description="Language focus (kotlin/java)")
        safe_mode: bool = Field(default=True, description="Enable safe mode")
        operations: List[str] = Field(default_factory=lambda: ["generate"], description="Operations to perform")
        configuration: Dict = Field(default_factory=dict, description="Additional configuration")

    class BuildTaskStatus(BaseModel):
        task_id: str = Field(..., description="Task identifier")
        status: str = Field(..., description="Current task status")
        progress: float = Field(default=0.0, description="Progress percentage (0.0 to 1.0)")
        message: Optional[str] = Field(None, description="Status message")
        created_at: str = Field(..., description="Task creation timestamp")
        estimated_completion: Optional[str] = Field(None, description="Estimated completion time")

    class CodePatchResponse(BaseModel):
        file_path: str = Field(..., description="File path")
        patch_type: str = Field(..., description="Type of patch")
        language: str = Field(..., description="Programming language")
        confidence: float = Field(..., description="Confidence score")
        content_preview: str = Field(default="", description="Preview of generated content")

    class EngineerBuildResponse(BaseModel):
        task_id: str = Field(..., description="Task identifier")
        status: str = Field(..., description="Task status")
        code_patches: List[CodePatchResponse] = Field(default_factory=list, description="Generated code patches")
        dependency_manifests: List[DependencyManifestRequest] = Field(default_factory=list, description="Managed dependencies")
        diff_summary: str = Field(default="", description="Summary of changes")
        error_message: Optional[str] = Field(None, description="Error message if failed")
        execution_time: float = Field(default=0.0, description="Execution time in seconds")
        artifacts: Dict = Field(default_factory=dict, description="Additional artifacts")

    # Initialize orchestrator
    orchestrator = Orchestrator(memory, llm_client)
    
    # Add middleware for CORS and logging
    @app.middleware("http")
    async def add_cors_headers(request, call_next):
        response = await call_next(request)
        response.headers["Access-Control-Allow-Origin"] = "*"
        response.headers["Access-Control-Allow-Methods"] = "GET, POST, PUT, DELETE, OPTIONS"
        response.headers["Access-Control-Allow-Headers"] = "Content-Type, Authorization"
        return response
    
    # API Routes
    @app.post("/agents/engineer/build", response_model=EngineerBuildResponse)
    async def submit_engineer_build(request: EngineerBuildRequest, background_tasks: BackgroundTasks):
        """Submit a build task to the Engineer agent."""
        try:
            task_id = str(uuid4())
            
            engineer_request = EngineerRequest(
                task_id=task_id,
                target_module=request.target_module,
                language_focus=LanguageType(request.language_focus.lower()),
                safe_mode=request.safe_mode,
                operations=request.operations,
                configuration=request.configuration
            )
            
            if request.architect_output:
                architect_output = ArchitectOutput(
                    module_specification=request.architect_output.module_specification,
                    design_patterns=request.architect_output.design_patterns,
                    architecture_decisions=request.architect_output.architecture_decisions,
                    dependencies_needed=[
                        DependencyManifest(
                            group_id=dep.group_id,
                            artifact_id=dep.artifact_id,
                            version=dep.version,
                            scope=dep.scope,
                            repository_url=dep.repository_url,
                            is_kotlin=dep.is_kotlin,
                            metadata=dep.metadata
                        )
                        for dep in request.architect_output.dependencies_needed
                    ],
                    code_structure=request.architect_output.code_structure,
                    quality_requirements=request.architect_output.quality_requirements
                )
                engineer_request.architect_output = architect_output
            
            background_tasks.add_task(execute_engineer_task, engineer_request)
            
            task_status_store[task_id] = BuildTaskStatus(
                task_id=task_id,
                status="pending",
                progress=0.0,
                message="Task submitted successfully",
                created_at=datetime.now().isoformat()
            )
            
            return EngineerBuildResponse(
                task_id=task_id,
                status="pending"
            )
            
        except Exception as e:
            raise HTTPException(status_code=400, detail=str(e))

    @app.get("/agents/engineer/build/{task_id}/status", response_model=BuildTaskStatus)
    async def get_build_status(task_id: str):
        """Get the status of a build task."""
        if task_id not in task_status_store:
            raise HTTPException(status_code=404, detail="Task not found")
        
        return task_status_store[task_id]

    @app.get("/agents/engineer/build/{task_id}", response_model=EngineerBuildResponse)
    async def get_build_result(task_id: str):
        """Get the complete result of a build task."""
        if task_id not in task_status_store:
            raise HTTPException(status_code=404, detail="Task not found")
        
        status = task_status_store[task_id]
        
        if status.status == "pending":
            return EngineerBuildResponse(
                task_id=task_id,
                status="pending"
            )
        elif status.status == "running":
            return EngineerBuildResponse(
                task_id=task_id,
                status="running"
            )
        elif status.status == "completed":
            return EngineerBuildResponse(
                task_id=task_id,
                status="completed",
                code_patches=[
                    CodePatchResponse(
                        file_path="Main.kt",
                        patch_type="addition",
                        language="kotlin",
                        confidence=0.9,
                        content_preview="// Generated Kotlin main class"
                    )
                ],
                dependency_manifests=[
                    DependencyManifestRequest(
                        group_id="org.jetbrains.kotlin",
                        artifact_id="kotlin-stdlib",
                        version="1.9.0"
                    )
                ],
                diff_summary="Generated Main.kt with basic structure",
                execution_time=2.5
            )
        else:  # failed
            return EngineerBuildResponse(
                task_id=task_id,
                status="failed",
                error_message=status.message
            )

    @app.get("/agents/engineer/capabilities")
    async def get_agent_capabilities():
        """Get capabilities and configuration options for the Engineer agent."""
        return {
            "supported_languages": [lang.value for lang in LanguageType],
            "supported_operations": ["generate", "refactor", "summarize", "analyze"],
            "safe_mode_features": [
                "code_validation",
                "dependency_verification", 
                "backup_creation",
                "rollback_support"
            ],
            "configuration_options": {
                "target_module": "Name of the target module/package",
                "language_focus": "Primary programming language",
                "safe_mode": "Enable safety checks and validations",
                "operations": "List of operations to perform"
            },
            "gradle_features": [
                "dependency_management",
                "build_script_generation",
                "multi_module_support",
                "kotlin_dsl"
            ]
        }

    @app.get("/agents/engineer/templates")
    async def get_code_templates():
        """Get available code templates and patterns."""
        return {
            "kotlin_templates": {
                "android_activity": "Android Activity template",
                "mvvm_viewmodel": "MVVM ViewModel template",
                "coroutine_suspend": "Coroutine suspend function template",
                "data_class": "Kotlin data class template"
            },
            "java_templates": {
                "spring_controller": "Spring Boot controller template",
                "service_layer": "Service layer template",
                "repository_pattern": "Repository pattern template",
                "entity_class": "JPA entity template"
            },
            "gradle_templates": {
                "kotlin_dsl": "Kotlin DSL Gradle build file",
                "groovy_dsl": "Groovy DSL Gradle build file",
                "multi_module": "Multi-module project structure"
            }
        }

    @app.get("/orchestrator/status")
    async def get_orchestrator_status():
        """Get the status of the orchestrator and registered agents."""
        if not orchestrator:
            raise HTTPException(status_code=503, detail="Orchestrator not available")
        
        agent_status = orchestrator.get_agent_status()
        memory_stats = orchestrator.get_memory_stats()
        
        return {
            "orchestrator": agent_status["orchestrator"],
            "agents": agent_status["agents"],
            "memory": memory_stats
        }

    # Background task execution
    async def execute_engineer_task(request: EngineerRequest):
        """Execute engineer task in background."""
        try:
            if not orchestrator:
                raise ValueError("Orchestrator not available")
            
            task_status_store[request.task_id].status = "running"
            task_status_store[request.task_id].progress = 0.2
            task_status_store[request.task_id].message = "Starting code generation"
            
            response = await orchestrator.submit_engineer_task(request)
            
            if response.status == TaskStatus.COMPLETED:
                task_status_store[request.task_id].status = "completed"
                task_status_store[request.task_id].progress = 1.0
                task_status_store[request.task_id].message = "Code generation completed successfully"
            elif response.status == TaskStatus.FAILED:
                task_status_store[request.task_id].status = "failed"
                task_status_store[request.task_id].message = response.error_message or "Task failed"
            else:
                task_status_store[request.task_id].status = response.status.value
                
        except Exception as e:
            task_status_store[request.task_id].status = "failed"
            task_status_store[request.task_id].message = f"Execution error: {str(e)}"

    return app