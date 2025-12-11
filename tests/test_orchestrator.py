from __future__ import annotations

import pytest
from structlog.testing import capture_logs

from metadevdroid.core import (
    AgentContext,
    AgentExecutionError,
    InMemorySharedMemory,
    Orchestrator,
    configure_logging,
)


class EchoAgent:
    def __init__(self, name: str) -> None:
        self.name = name

    def run(self, *, state, shared_memory, model_providers):  # pragma: no cover - exercised via orchestrator
        return AgentContext(
            name=self.name,
            status="completed",
            output=f"completed-{state.pipeline.current_phase}",
            metadata={"phase": state.pipeline.current_phase},
        )


def test_orchestrator_runs_pipeline_successfully() -> None:
    configure_logging(force=True)
    memory = InMemorySharedMemory()

    orchestrator = Orchestrator(
        memory=memory,
        model_providers={"llm": object()},
        agent_registry={
            "plan": [EchoAgent("planner")],
            "build": [EchoAgent("builder")],
        },
        phases=["plan", "build"],
    )

    state = orchestrator.run()

    assert state.pipeline.status == "completed"
    assert state.pipeline.completed_phases == ["plan", "build"]
    assert set(state.agents.keys()) == {"planner", "builder"}
    assert state.agents["planner"].metadata["phase"] == "plan"
    assert "workflow_blueprint" in state.artifacts


def test_orchestrator_logs_structured_error_and_marks_failure() -> None:
    configure_logging(force=True)
    memory = InMemorySharedMemory()

    class FailingAgent:
        name = "broken"

        def run(self, *, state, shared_memory, model_providers):  # pragma: no cover - orchestrator exercise
            raise RuntimeError("boom")

    with capture_logs() as cap_logs:
        orchestrator = Orchestrator(
            memory=memory,
            agent_registry={"plan": [FailingAgent()]},
            phases=["plan"],
        )

        with pytest.raises(AgentExecutionError):
            orchestrator.run()

    failure_events = [entry for entry in cap_logs if entry["event"] == "operation_failed"]
    assert any(entry.get("operation") == "agent_run" for entry in failure_events)

    state = memory.get_system_state()
    assert state.pipeline.status == "failed"
    assert state.pipeline.error is not None
