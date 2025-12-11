# Metadevdroid Core Runtime

This repository hosts the first iteration of the metadevdroid runtime. It provides:

- Dataclasses that describe the global system state of an automation run
- A shared-memory abstraction (plus a simple in-memory implementation) that can be swapped for Redis, Postgres, etc.
- An orchestrator that coordinates phases, agents, and (future) LangGraph workflows
- Structured logging + error handling primitives built on top of Python's stdlib logging and `structlog`

The runtime can be extended by registering additional agents or swapping the shared-memory backend. For a detailed walkthrough of every component see [docs/core_runtime.md](docs/core_runtime.md).

## Development

The project is managed via `pyproject.toml` with the source code under `src/`. Run the automated tests with:

```bash
pytest
```

## Tests

Unit tests live under `tests/` and focus on:

- Orchestrator happy-path flows over mocked agents
- Structured logging + error envelopes when failures occur

## Documentation

See [docs/core_runtime.md](docs/core_runtime.md) for a deeper explanation of:

- System state entities
- Orchestrator life-cycle and scheduling hooks
- Logging, error handling, and how agents can register with the orchestrator
