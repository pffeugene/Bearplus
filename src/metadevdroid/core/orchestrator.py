from __future__ import annotations

from datetime import datetime
from typing import Any, Callable, Dict, Mapping, Optional, Protocol, Sequence

from .exceptions import AgentExecutionError, ConfigurationError, CoreRuntimeError, structured_errors
from .logging_config import get_logger
from .memory import SharedMemory
from .system_state import AgentContext, SystemState


class Agent(Protocol):
    """Protocol describing the minimum surface area for orchestrated agents."""

    name: str

    def run(
        self,
        *,
        state: SystemState,
        shared_memory: SharedMemory,
        model_providers: Mapping[str, Any],
    ) -> AgentContext:
        ...


class LangGraphWorkflow:
    """Container for LangGraph workflow definitions without taking a hard dependency."""

    def __init__(self, name: str = "default") -> None:
        self.name = name

    def build(self, state: Optional[SystemState] = None) -> Dict[str, Any]:
        metadata = state.metadata.to_dict() if state else {}
        return {
            "name": self.name,
            "nodes": [],
            "edges": [],
            "metadata": metadata,
        }


SchedulerFn = Callable[[str, Sequence[Agent], SystemState], Sequence[Agent]]


class Orchestrator:
    """Coordinates shared memory, agents, and workflows for a single run."""

    def __init__(
        self,
        *,
        memory: SharedMemory,
        model_providers: Optional[Mapping[str, Any]] = None,
        agent_registry: Optional[Mapping[str, Sequence[Agent]]] = None,
        phases: Optional[Sequence[str]] = None,
        workflow: Optional[LangGraphWorkflow] = None,
        scheduler: Optional[SchedulerFn] = None,
    ) -> None:
        if memory is None:
            raise ConfigurationError("Shared memory implementation is required")

        self.memory = memory
        self.model_providers = dict(model_providers or {})
        registry = agent_registry or {}
        self.agent_registry: Dict[str, list[Agent]] = {
            phase: list(agents)
            for phase, agents in registry.items()
        }
        self.phases = list(phases or ("bootstrap", "plan", "build", "validate"))
        self.workflow = workflow or LangGraphWorkflow()
        self.scheduler = scheduler
        self.logger = get_logger(__name__)

    def register_agent(self, phase: str, agent: Agent) -> None:
        self.agent_registry.setdefault(phase, [])
        self.agent_registry[phase].append(agent)

    def run(self) -> SystemState:
        self.logger.info("orchestrator_start", phases=self.phases)
        state = self.memory.get_system_state()

        workflow_blueprint = self.workflow.build(state)
        state.record_artifact("workflow_blueprint", workflow_blueprint)

        try:
            for phase in self.phases:
                self._execute_phase(phase, state)
        except CoreRuntimeError as exc:
            self._finalize_state(state, status="failed", error=str(exc))
            self.logger.error("orchestrator_failed", error=str(exc))
            raise
        except Exception as exc:  # pragma: no cover - defensive
            self._finalize_state(state, status="failed", error=str(exc))
            self.logger.exception("orchestrator_failed", error=str(exc))
            raise
        else:
            self._finalize_state(state, status="completed")
            self.logger.info(
                "orchestrator_complete",
                pipeline_status=state.pipeline.status,
                completed_phases=list(state.pipeline.completed_phases),
            )
            return state

    @structured_errors("execute_phase")
    def _execute_phase(self, phase: str, state: SystemState) -> None:
        state.pipeline.mark_phase_start(phase)
        agents = self._schedule_agents(phase, state)

        if not agents:
            self.logger.info("phase_skipped", phase=phase)
            state.pipeline.mark_phase_complete(phase)
            return

        try:
            for agent in agents:
                context = self._invoke_agent(agent, state)
                state.update_agent(context)
        except Exception as exc:
            state.pipeline.mark_phase_complete(phase, succeeded=False, error=str(exc))
            raise
        else:
            state.pipeline.mark_phase_complete(phase)

    def _finalize_state(self, state: SystemState, *, status: str, error: Optional[str] = None) -> None:
        state.pipeline.status = status
        state.pipeline.error = error
        state.pipeline.updated_at = datetime.utcnow()
        self.memory.write_system_state(state)

    def _schedule_agents(self, phase: str, state: SystemState) -> Sequence[Agent]:
        registry_entry = self.agent_registry.get(phase)
        wildcard_entry = self.agent_registry.get("*")
        candidates: Sequence[Agent] = tuple(registry_entry or wildcard_entry or ())
        if self.scheduler is None:
            return candidates
        scheduled = self.scheduler(phase, candidates, state)
        return tuple(scheduled)

    @structured_errors("agent_run")
    def _invoke_agent(self, agent: Agent, state: SystemState) -> AgentContext:
        try:
            context = agent.run(
                state=state,
                shared_memory=self.memory,
                model_providers=self.model_providers,
            )
        except CoreRuntimeError:
            raise
        except Exception as exc:  # pragma: no cover - safety net
            raise AgentExecutionError(
                f"Agent '{getattr(agent, 'name', 'unknown')}' failed with: {exc}"
            ) from exc

        if not isinstance(context, AgentContext):
            raise AgentExecutionError(
                f"Agent '{getattr(agent, 'name', 'unknown')}' must return an AgentContext"
            )

        self.logger.info(
            "agent_completed",
            agent=context.name,
            status=context.status,
            phase=state.pipeline.current_phase,
        )
        return context
