# Architect agent

## What it does

The `ArchitectAgent` synthesizes:

- System topology (services, boundaries, data flow)
- Stack choices (language/runtime, storage, observability)
- Project structure (folders, layering, deployment)
- API schemas (request/response models, endpoints)

It consumes prior Market outputs from `SharedMemory` under `market.outputs`.

## Persistence

On completion the agent persists:

- Architecture blueprint markdown in SQLite (artifact ref like `sqlite://artifacts/<id>`)
- Component embedding vectors in the vector store (default implementation is SQLite-backed; swap for Chroma in production)
- A quick-reference snippet in the cache (default is in-memory; swap for Redis in production)

## API usage

Run the API:

```bash
python -m uvicorn metadevdroid.api.app:app --reload
```

Call the agent:

```bash
curl -X POST http://localhost:8000/agents/architect/design \
  -H 'content-type: application/json' \
  -d '{"market_outputs": "We are building a B2B invoice reconciliation SaaS for SMBs"}'
```

Response contains references to the saved assets:

```json
{
  "run_id": "...",
  "blueprint_ref": "sqlite://artifacts/1",
  "component_vectors": {"collection": "sqlite-chroma://architect_components:<run_id>", "ids": ["..."]},
  "quickref_key": "architect:quickref:<run_id>"
}
```

## SOP: extending architecture templates

1. Edit `src/metadevdroid/agents/templates.py`.
2. Keep placeholders stable. Today the architect template expects:
   - `{market_outputs}`
3. If you add new placeholders, update:
   - `ArchitectAgent._build_prompt`
   - the mocked-LLM tests that assert prompt assembly
4. Prefer adding new Markdown sections rather than changing existing headings.
   The component extractor currently looks for a `## Components` section with bullet points.
5. When changing the output format, update `_extract_components` accordingly and add/adjust unit tests.
