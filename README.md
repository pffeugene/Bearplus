# MetadevDroid API (FastAPI)

## Local run (Docker)

Prereqs: Docker + Docker Compose

```bash
make up
```

OpenAPI docs:
- http://localhost:8000/docs

Health:
- http://localhost:8000/health

### Get a dev token

The compose file sets `ADMIN_USERNAME=admin` and `ADMIN_PASSWORD=admin` for local development.

```bash
curl -s -X POST http://localhost:8000/auth/token \
  -H 'Content-Type: application/x-www-form-urlencoded' \
  -d 'username=admin&password=admin&scope=projects:read projects:write pipelines:run'
```

Use the returned `access_token`:

```bash
TOKEN="..."
curl -H "Authorization: Bearer $TOKEN" http://localhost:8000/projects
```

### Trigger a (mocked) pipeline run

```bash
curl -s -X POST http://localhost:8000/pipelines/run \
  -H "Authorization: Bearer $TOKEN" \
  -H 'Content-Type: application/json' \
  -d '{"project_id":"<project-id>","pipeline":"generate"}'
```

Check status:

```bash
curl -H "Authorization: Bearer $TOKEN" http://localhost:8000/pipelines/runs/<run-id>
```

## Notes

- SQLite DB is volume-mapped to `./data/metadevdroid.sqlite`.
- Redis/Chroma/Ollama are included for a realistic local stack; the API currently only performs lightweight connectivity checks on startup.
