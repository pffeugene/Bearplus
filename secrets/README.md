# Secrets

This directory contains **development defaults** used by Docker Compose `secrets:`.

For staging/production, replace these files with strong values and proper TLS certificates:

- `postgres_password.txt`
- `grafana_admin_password.txt`
- `backend_secret_key.txt`
- `tls.crt` / `tls.key`

Docker Compose will mount them into containers under `/run/secrets/<secret_name>`.
