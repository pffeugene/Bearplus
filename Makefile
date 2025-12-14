.PHONY: up down build pull restart logs ps clean verify

up:
	docker compose up -d --build

build:
	docker compose build

pull:
	docker compose pull

down:
	docker compose down

restart:
	docker compose restart

logs:
	docker compose logs -f --tail=200

ps:
	docker compose ps

clean:
	docker compose down -v --remove-orphans

verify:
	@echo "Checking UI and API endpoints (self-signed TLS)..."
	@curl -kfsS https://localhost/healthz >/dev/null && echo "nginx: ok"
	@curl -kfsS https://localhost/api/healthz && echo "\nbackend: ok"
	@echo "Open https://localhost/ in a browser (accept the self-signed cert)."
