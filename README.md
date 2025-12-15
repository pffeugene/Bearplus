# metadevdroid

Agent orchestrator + FastAPI surface.

## Running the API

```bash
python -m uvicorn metadevdroid.api.app:app --reload
```

## Architect agent

`POST /agents/architect/design` synthesizes an architecture blueprint from prior Market outputs.

See: `docs/architect-agent.md`.
