"""MetaDevDroid - Multi-agent development system with QA capabilities."""

__version__ = "0.1.0"
__author__ = "MetaDevDroid Team"
__description__ = "Multi-agent development system with QA capabilities"

# Core imports
from .memory.shared_memory import SharedMemory
from .agents.qa import QAEngineerAgent, QAConfiguration, TestType, CoverageLevel
from .orchestrator.orchestrator import Orchestrator, PipelineExecution, AgentArtifact
from .api.qa_routes import router as qa_router

__all__ = [
    "SharedMemory",
    "QAEngineerAgent", 
    "QAConfiguration",
    "TestType",
    "CoverageLevel",
    "Orchestrator",
    "PipelineExecution",
    "AgentArtifact",
    "qa_router",
]