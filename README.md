# Docker Compose Production Stack

This repository provides a runnable, production-style Docker Compose stack with:

- **Backend**: FastAPI + Uvicorn (`backend/`)
- **UI**: Streamlit (`ui/`)
- **Data/infra**: PostgreSQL, Redis, ChromaDB, Ollama
- **Edge**: Nginx reverse proxy terminating TLS
- **Monitoring**: Prometheus + Grafana + exporters (nginx/postgres/redis)

## Quick start (local)

Prereqs: Docker + Docker Compose v2.

```bash
cp .env.example .env
make up
make ps
```

Then open:

- UI: `https://localhost/`
- API (proxied): `https://localhost/api/`
- API health: `https://localhost/api/healthz`
- Backend docs: `https://localhost/api/docs`
- Prometheus: `https://localhost/prometheus/`
- Grafana: `https://localhost/grafana/`

Notes:
- TLS is terminated at Nginx using a **self-signed** cert in `./secrets/tls.(crt|key)`. Your browser will warn; proceed for local testing.
- Ollama starts with an empty model cache; you can later pull a model:
  ```bash
  docker compose exec ollama ollama pull llama3
  ```

## Verification

After `make up`:

```bash
make verify
```

You should see a JSON response from the backend health endpoint.

## Environments / configuration

### `.env`

Docker Compose variable defaults are provided, but you can override them by creating `.env`:

- `DOMAIN` (used by Grafana/Prometheus external URLs)
- `HTTP_PORT`, `HTTPS_PORT`
- `POSTGRES_DB`, `POSTGRES_USER`

See `.env.example`.

### Secrets

This stack mounts secrets using Docker Compose `secrets:`.

Local/dev defaults are provided in `./secrets/*.txt`:

- `secrets/postgres_password.txt`
- `secrets/grafana_admin_password.txt`
- `secrets/backend_secret_key.txt`
- `secrets/tls.crt` / `secrets/tls.key`

For staging/production:
1. Replace those files with strong values (or map them to your secret manager output).
2. Set `DOMAIN` to your real hostname.
3. Replace `tls.crt`/`tls.key` with a real certificate.

## Networks / volumes

The Compose file creates 3 networks:

- `frontend`: only Nginx is published to the host
- `backend` (**internal**): app + monitoring network
- `data` (**internal**): databases/model stores

Persistent volumes:

- `postgres_data`, `redis_data`
- `chroma_data` (ChromaDB persistence)
- `ollama_data` (Ollama model cache)
- `prometheus_data`, `grafana_data`

## Logging

- Docker logging driver is configured as `json-file` with rotation.
- Nginx access logs are emitted in JSON format to stdout.
- The backend app logs in JSON by default (set `LOG_FORMAT=text` to disable).

## Useful commands

```bash
make up        # build + start
make logs      # follow logs
make down      # stop
make clean     # stop + remove volumes
```
