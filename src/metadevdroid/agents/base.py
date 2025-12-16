from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Protocol


@dataclass(frozen=True)
class RunContext:
    run_id: str
    app_spec: dict[str, Any]
    prior_outputs: dict[str, Any]


@dataclass
class AgentResult:
    run_id: str
    agent_name: str
    output: dict[str, Any]
    artifacts: dict[str, Any] = field(default_factory=dict)
    logs: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "run_id": self.run_id,
            "agent_name": self.agent_name,
            "output": self.output,
            "artifacts": self.artifacts,
            "logs": self.logs,
        }


class BaseAgent(Protocol):
    name: str

    def run(self, ctx: RunContext) -> AgentResult: ...
