"""
MetaDevDroid: AI-powered development assistant using FastAPI, LangChain, and LangGraph.
"""

__version__ = "0.1.0"
__author__ = "MetaDevDroid Team"

from .config import get_settings

# Core runtime components
from .core import (
    bootstrap_core_runtime,
    CoreRuntime,
    create_core_runtime,
    SystemState,
    Orchestrator,
    WorkflowDefinition,
    WorkflowExecution,
    WorkflowTask,
)

__all__ = [
    "__version__",
    "__author__", 
    "get_settings",
    # Core runtime
    "bootstrap_core_runtime",
    "CoreRuntime",
    "create_core_runtime",
    "SystemState",
    "Orchestrator", 
    "WorkflowDefinition",
    "WorkflowExecution",
    "WorkflowTask",
]
