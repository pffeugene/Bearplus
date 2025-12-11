from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Dict, List, Optional


@dataclass(slots=True)
class ProjectMetadata:
    """Information about the project being orchestrated."""

    name: str = "metadevdroid"
    repository_url: Optional[str] = None
    default_branch: str = "main"
    maintainers: List[str] = field(default_factory=list)
    tags: Dict[str, str] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "repository_url": self.repository_url,
            "default_branch": self.default_branch,
            "maintainers": list(self.maintainers),
            "tags": dict(self.tags),
        }


@dataclass(slots=True)
class PipelineStatus:
    """Represents high-level progress of the orchestrated pipeline."""

    current_phase: str = "bootstrap"
    completed_phases: List[str] = field(default_factory=list)
    status: str = "idle"
    started_at: datetime = field(default_factory=datetime.utcnow)
    updated_at: datetime = field(default_factory=datetime.utcnow)
    error: Optional[str] = None

    def mark_phase_start(self, phase: str) -> None:
        self.current_phase = phase
        self.status = "running"
        self.updated_at = datetime.utcnow()

    def mark_phase_complete(self, phase: str, *, succeeded: bool = True, error: Optional[str] = None) -> None:
        if phase not in self.completed_phases and succeeded:
            self.completed_phases.append(phase)
        self.status = "completed" if succeeded else "failed"
        self.error = error
        self.updated_at = datetime.utcnow()


@dataclass(slots=True)
class AgentContext:
    """Execution metadata for an individual agent invocation."""

    name: str
    status: str = "idle"
    last_run: datetime = field(default_factory=datetime.utcnow)
    output: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "status": self.status,
            "last_run": self.last_run.isoformat(),
            "output": self.output,
            "metadata": dict(self.metadata),
        }


@dataclass
class SystemState:
    """Container describing the overall orchestrator state."""

    metadata: ProjectMetadata = field(default_factory=ProjectMetadata)
    pipeline: PipelineStatus = field(default_factory=PipelineStatus)
    agents: Dict[str, AgentContext] = field(default_factory=dict)
    artifacts: Dict[str, Any] = field(default_factory=dict)

    def update_agent(self, context: AgentContext) -> None:
        self.agents[context.name] = context

    def get_agent(self, name: str) -> Optional[AgentContext]:
        return self.agents.get(name)

    def record_artifact(self, key: str, value: Any) -> None:
        self.artifacts[key] = value

    def to_dict(self) -> Dict[str, Any]:
        return {
            "metadata": self.metadata.to_dict(),
            "pipeline": {
                "current_phase": self.pipeline.current_phase,
                "completed_phases": list(self.pipeline.completed_phases),
                "status": self.pipeline.status,
                "started_at": self.pipeline.started_at.isoformat(),
                "updated_at": self.pipeline.updated_at.isoformat(),
                "error": self.pipeline.error,
            },
            "agents": {k: v.to_dict() for k, v in self.agents.items()},
            "artifacts": dict(self.artifacts),
        }
