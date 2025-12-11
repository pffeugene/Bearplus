# Core Runtime Overview

The metadevdroid core runtime provides the primitives for coordinating an automated software pipeline. It is intentionally lightweight so it can be embedded inside different hosting environments while still exposing the hooks required by future LangGraph-based workflows.

## System State Model

The runtime represents long-lived state with dataclasses under `metadevdroid.core.system_state`:

- **ProjectMetadata** – describes the repository under automation (name, URL, default branch, maintainers, arbitrary tags).
- **PipelineStatus** – captures phase progression, the overall status (`idle`, `running`, `completed`, `failed`), timestamps, and the most recent error message. Helper methods (`mark_phase_start`/`mark_phase_complete`) keep the timestamps and histories consistent.
- **AgentContext** – stores per-agent execution details (status, last run timestamp, output payload, metadata such as the phase that invoked the agent).
- **SystemState** – aggregates the above and exposes helpers to update agent contexts and persist artifacts (for example, the stubbed LangGraph blueprint used during orchestration).

These dataclasses serialize cleanly via `to_dict()` so they can be mirrored to UI surfaces or alternative storage layers.

## Shared Memory Abstraction

`SharedMemory` defines a CRUD-oriented interface (`create`, `read`, `update`, `delete`) plus helpers to `get_system_state` and `write_system_state`. All implementations must store `SystemState` objects under the reserved `__system_state__` key.

The repository ships with `InMemorySharedMemory`, a thread-safe dictionary-backed reference implementation suitable for testing. Production deployments can subclass `SharedMemory` to back the runtime with Redis, Postgres, Firestore, etc.

## Logging & Error Handling

`metadevdroid.core.logging_config.configure_logging()` wires stdlib logging and `structlog` together. It ships with sensible defaults (JSON renderer, timestamps, stack traces) and supports `force=True` when a caller needs to reconfigure logging (e.g., during tests).

The exception hierarchy lives in `metadevdroid.core.exceptions`:

- `CoreRuntimeError` is the base class.
- Specialized subclasses (`ConfigurationError`, `MemoryOperationError`, `AgentExecutionError`, `PipelineExecutionError`) provide intent-specific failure types.

The `structured_errors(operation)` decorator binds a logger and ensures every wrapped method emits structured success/error envelopes. For ad-hoc handling, the `error_envelope` helper builds a consistent payload (`operation`, `error_type`, `message`). These primitives are used by the orchestrator to guarantee that both happy-path and exceptional flows produce machine-parseable logs.

## Orchestrator Flow

`Orchestrator` is dependency-injected with:

- `SharedMemory` implementation
- `model_providers` dictionary (LLMs, embedding models, vector stores, etc.)
- `agent_registry` mapping phases to lists of agent objects
- Optional `phases` override, `LangGraphWorkflow` builder, and scheduler callback

### Execution Lifecycle

1. Load the persisted `SystemState` from shared memory.
2. Build (or receive) a LangGraph workflow blueprint via `LangGraphWorkflow.build()` and store it as an artifact for observability.
3. Iterate through the configured phases:
   - Mark the phase as running, resolve/schedule agents, and invoke them serially.
   - Each agent receives the mutable `SystemState`, the shared memory handle, and any configured model providers. Successful runs return an `AgentContext` so the orchestrator can keep rich telemetry.
   - Failures are intercepted by the `structured_errors` decorator which logs structured envelopes and converts unexpected issues into `PipelineExecutionError` instances. The pipeline status is updated to `failed` and persisted immediately.
4. After all phases succeed, finalize the pipeline (`status=completed`, timestamps, final write to memory).

The optional scheduler hook (`scheduler(phase, agents, state)`) allows future iterations to inject LangGraph-driven routing logic or prioritize agents dynamically without changing the orchestrator core.

### Agent Registration

Agents only need to implement the `Agent` protocol exposed by the orchestrator module:

```python
from metadevdroid.core import AgentContext, InMemorySharedMemory, Orchestrator

class MyAgent:
    name = "planner"

    def run(self, *, state, shared_memory, model_providers):
        # inspect state, call models, persist artifacts via shared_memory
        return AgentContext(name=self.name, status="completed", output="plan ready")

memory = InMemorySharedMemory()
orchestrator = Orchestrator(memory=memory, agent_registry={"plan": [MyAgent()]})
orchestrator.run()
```

Agents can also be registered at runtime via `orchestrator.register_agent("phase", agent_instance)`.

## LangGraph Stub

`LangGraphWorkflow` is intentionally minimal: it exposes a `.build(state)` hook that currently returns a stub graph definition (`nodes`, `edges`, metadata). Production deployments can subclass it to emit real LangGraph graphs or even execute them before delegating to classic agents.

## Testing Strategy

The initial test suite (`tests/test_orchestrator.py`) exercises two critical behaviors:

1. **Happy path** – agents run across multiple phases, the shared state mutates as expected, and the workflow blueprint artifact is persisted.
2. **Error handling** – a failing agent produces structured log envelopes (`operation_failed`, `operation=agent_run`) and the persisted pipeline status reflects the failure (`status=failed`, `error` populated).

This foundation ensures that future agents, schedulers, or workflow integrations can rely on predictable state transitions and observability signals.
