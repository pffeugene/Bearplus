# DevOps agent module (Android CI/CD)

## Overview

`metadevdroid.agents.devops.DevOpsAgent` generates Android CI/CD and release shipping artifacts:

- Android CI/CD plans (build/test/release sequence)
- Build pipeline step lists suitable for CI systems
- APK/AAB signing guidance (keystore handling + Gradle signingConfigs)
- Store deployment checklist (Google Play rollout and validation)

It is integrated into the `Orchestrator` immediately **after** the QA stage. The orchestrator is stage-based (`[[qa], [devops]]`) so that future agents (e.g., monitoring/observability agents) can be added to the same stage as DevOps and executed in parallel.

## Persistence (SharedMemory)

The agent persists release pipeline artifacts into `SharedMemory`:

- **SQLite**: release plans + agent outputs
- **Chroma-like SOP embeddings**: stored as SOP documents (stubbed into SQLite in this implementation; can be swapped for real Chroma)
- **Redis-like pipeline triggers**: a trigger key is written to Redis when configured, otherwise an in-memory fallback is used

### SQLite schema (created automatically)

- `agent_outputs(run_id, agent_name, output_json, artifacts_json, created_at)`
- `release_plans(id, run_id, plan_json, created_at)`
- `sops(id, name, text, metadata_json, created_at)`

## FastAPI endpoint

`POST /agents/devops/ship`

Request:

```json
{
  "run_id": "optional-client-run-id",
  "app_spec": {
    "app_name": "MyApp",
    "package_name": "com.example.myapp"
  },
  "force_rerun_qa": false
}
```

Response shape (high level):

```json
{
  "run_id": "...",
  "qa": { "agent_name": "qa", "output": { ... }, "logs": [ ... ] },
  "devops": {
    "agent_name": "devops",
    "output": {
      "release_plan_id": 1,
      "release_plan": { ... },
      "pipeline_trigger_key": "pipeline:android:ship:..."
    },
    "logs": [ ... ]
  }
}
```

## Environment variables and required secrets

### SharedMemory

- `METADEVDROID_SHARED_MEMORY_SQLITE_PATH` (default: `/tmp/metadevdroid_shared.sqlite`)
- `METADEVDROID_CHROMA_PERSIST_DIR` or `CHROMA_PERSIST_DIR` (optional)
  - If set and the `chromadb` Python package is installed, SOP documents are written to a persistent Chroma collection.
  - If unset (default), SOPs are stored in SQLite as a lightweight fallback.
- `METADEVDROID_CHROMA_COLLECTION` (default: `metadevdroid_sops`)
- `REDIS_URL` (optional)
  - If set and the `redis` Python package is available, triggers are written to Redis.

### Android signing (CI secrets)

Typically provided as CI secrets (names used in the generated guidance):

- `ANDROID_KEYSTORE_BASE64`
- `ANDROID_KEYSTORE_PASSWORD`
- `ANDROID_KEY_ALIAS`
- `ANDROID_KEY_PASSWORD`

### Google Play deployment

- `GOOGLE_PLAY_SERVICE_ACCOUNT_JSON` (recommended)
  - Service account JSON with Play Developer API access.

## Extending DevOps patterns for new deployment targets

To add a new deployment target (e.g., iOS TestFlight, Firebase App Distribution, Huawei AppGallery):

1. Create a new agent in `src/metadevdroid/agents/` implementing `run(ctx: RunContext) -> AgentResult`.
2. Persist target-specific artifacts into `SharedMemory`:
   - store the plan/checklist into `release_plans`
   - add reusable SOPs into `sops`
   - write a pipeline trigger key to `triggers`
3. Register it in the orchestrator as a new stage (or alongside an existing stage if it can run in parallel).
4. Add an API endpoint mirroring `/agents/devops/ship` (or expand the existing endpoint to accept a `target` field).
5. Add mocked-LLM tests verifying:
   - orchestration ordering / data flow (reads prior agent outputs)
   - persistence (SQLite rows + triggers)
   - HTTP contract (request/response schema)
