"""
Core models for MetaDevDroid system.
"""

from dataclasses import dataclass, field
from typing import Dict, List, Optional, Any, Union
from enum import Enum
import uuid
from datetime import datetime


class LanguageType(Enum):
    """Supported programming languages."""
    KOTLIN = "kotlin"
    JAVA = "java"


class BuildTool(Enum):
    """Supported build tools."""
    GRADLE = "gradle"
    MAVEN = "maven"


class TaskStatus(Enum):
    """Task execution status."""
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


@dataclass
class CodeBlueprint:
    """Represents a code blueprint stored in SQLite."""
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    name: str = ""
    description: str = ""
    language: LanguageType = LanguageType.KOTLIN
    build_tool: BuildTool = BuildTool.GRADLE
    source_code: str = ""
    dependencies: List[str] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)
    created_at: datetime = field(default_factory=datetime.now)
    updated_at: datetime = field(default_factory=datetime.now)
    architect_output_id: Optional[str] = None


@dataclass
class DependencyManifest:
    """Represents Gradle dependency manifest."""
    group_id: str
    artifact_id: str
    version: str
    scope: str = "implementation"
    repository_url: Optional[str] = None
    is_kotlin: bool = False
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class CodePatch:
    """Represents a code patch/diff."""
    file_path: str
    original_content: str = ""
    modified_content: str = ""
    patch_type: str = "modification"  # addition, deletion, modification
    language: LanguageType = LanguageType.KOTLIN
    confidence: float = 0.0
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class ArchitectOutput:
    """Input from Architect agent."""
    module_specification: Dict[str, Any]
    design_patterns: List[str] = field(default_factory=list)
    architecture_decisions: List[str] = field(default_factory=list)
    dependencies_needed: List[DependencyManifest] = field(default_factory=list)
    code_structure: Dict[str, Any] = field(default_factory=dict)
    quality_requirements: Dict[str, Any] = field(default_factory=dict)


@dataclass
class EngineerRequest:
    """Request for Engineer agent actions."""
    task_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    architect_output: Optional[ArchitectOutput] = None
    target_module: str = ""
    language_focus: LanguageType = LanguageType.KOTLIN
    safe_mode: bool = True
    operations: List[str] = field(default_factory=list)  # generate, refactor, summarize, etc.
    configuration: Dict[str, Any] = field(default_factory=dict)
    created_at: datetime = field(default_factory=datetime.now)


@dataclass
class EngineerResponse:
    """Response from Engineer agent."""
    task_id: str
    status: TaskStatus
    code_patches: List[CodePatch] = field(default_factory=list)
    dependency_manifests: List[DependencyManifest] = field(default_factory=list)
    diff_summary: str = ""
    error_message: Optional[str] = None
    artifacts: Dict[str, Any] = field(default_factory=dict)
    execution_time: float = 0.0
    completed_at: Optional[datetime] = None


@dataclass
class TaskQueueEntry:
    """Redis task queue entry."""
    task_id: str
    request: EngineerRequest
    status: TaskStatus = TaskStatus.PENDING
    priority: int = 5  # 1-10, 10 is highest
    retry_count: int = 0
    created_at: datetime = field(default_factory=datetime.now)
    scheduled_at: datetime = field(default_factory=datetime.now)