# metadevdroid

Agent framework with a DevOps agent focused on Android CI/CD shipping workflows.

## Quickstart

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e '.[dev]'
uvicorn metadevdroid.api.app:app --reload
```

Then call:

```bash
curl -X POST http://127.0.0.1:8000/agents/devops/ship \
  -H 'Content-Type: application/json' \
  -d '{"run_id":"demo-run","app_spec":{"app_name":"MyApp","package_name":"com.example.myapp"}}'
```

## Documentation

- [DevOps agent module](docs/devops_agent.md)
