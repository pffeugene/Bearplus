from __future__ import annotations

import asyncio
import os
import uuid
from contextlib import asynccontextmanager
from typing import Any

import redis.asyncio as redis
from fastapi import Body, Depends, FastAPI, HTTPException, Request, Response, WebSocket, status
from fastapi.responses import JSONResponse
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest
from starlette.websockets import WebSocketDisconnect

from .auth import require_token
from .bus import EventBus, RedisEventBus
from .logging_config import configure_logging
from .orchestrator import Orchestrator
from .rate_limit import RateLimitExceeded, SlidingWindowRateLimiter
from .service import RealtimeService
from .store import EventStore, SharedMemoryEventStore


def _client_key_from_request(request: Request, token: str) -> str:
    host = request.client.host if request.client else "-"
    return f"{token}:{host}"


def _client_key_from_ws(ws: WebSocket, token: str) -> str:
    host = ws.client.host if ws.client else "-"
    return f"{token}:{host}"


def create_app(
    *,
    bus: EventBus | None = None,
    store: EventStore | None = None,
    auth_token: str | None = None,
    rate_limit_per_minute: int = 120,
    unlink_shared_memory_on_shutdown: bool = False,
) -> FastAPI:
    expected_token = auth_token or os.getenv("REALTIME_AUTH_TOKEN", "dev-token")

    limiter = SlidingWindowRateLimiter(limit=rate_limit_per_minute, window_seconds=60)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        configure_logging()

        app.state.bus = bus
        if app.state.bus is None:
            redis_url = os.getenv("REDIS_URL", "redis://localhost:6379/0")
            client = redis.from_url(redis_url)
            app.state.bus = RedisEventBus(client)

        app.state.store = store
        if app.state.store is None:
            app.state.store = SharedMemoryEventStore()

        app.state.service = RealtimeService(bus=app.state.bus, store=app.state.store)
        yield

        await app.state.bus.close()
        if hasattr(app.state.store, "close"):
            app.state.store.close()
        if unlink_shared_memory_on_shutdown and hasattr(app.state.store, "unlink"):
            app.state.store.unlink()

    app = FastAPI(lifespan=lifespan)

    def get_service() -> RealtimeService:
        return app.state.service

    def _require_http_auth(request: Request) -> str:
        return require_token(request, expected_token=expected_token)

    @app.get("/health")
    async def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/metrics")
    async def metrics() -> Response:
        return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)

    @app.get("/api/events")
    async def api_events(
        request: Request,
        since: int = 0,
        token: str = Depends(_require_http_auth),
        service: RealtimeService = Depends(get_service),
    ) -> JSONResponse:
        try:
            limiter.check(f"events:{_client_key_from_request(request, token)}")
        except RateLimitExceeded as e:
            raise HTTPException(status_code=status.HTTP_429_TOO_MANY_REQUESTS, detail=str(e))

        return JSONResponse({"events": service.replay_since(since), "latest_seq": service.latest_seq()})

    @app.post("/api/runs/start")
    async def start_run(
        request: Request,
        wait: bool = False,
        body: dict[str, Any] = Body(default_factory=dict),
        token: str = Depends(_require_http_auth),
        service: RealtimeService = Depends(get_service),
    ) -> dict[str, Any]:
        try:
            limiter.check(f"run:{_client_key_from_request(request, token)}")
        except RateLimitExceeded as e:
            raise HTTPException(status_code=status.HTTP_429_TOO_MANY_REQUESTS, detail=str(e))

        run_id = str(body.get("run_id") or uuid.uuid4())
        orch = Orchestrator(service=service)

        if wait:
            await orch.run(run_id=run_id)
        else:
            asyncio.create_task(orch.run(run_id=run_id))

        return {"run_id": run_id, "started": True, "wait": wait}

    @app.websocket("/ws/events")
    async def ws_events(ws: WebSocket) -> None:
        token = ws.query_params.get("token")
        if not token:
            auth_header = ws.headers.get("authorization") or ws.headers.get("Authorization")
            if auth_header and auth_header.lower().startswith("bearer "):
                token = auth_header.split(" ", 1)[1].strip()

        if token != expected_token:
            await ws.close(code=1008)
            return

        try:
            limiter.check(f"ws:{_client_key_from_ws(ws, token)}")
        except RateLimitExceeded:
            await ws.close(code=1013)
            return

        await ws.accept()

        service: RealtimeService = app.state.service
        since = int(ws.query_params.get("since") or 0)
        for event in service.replay_since(since):
            await ws.send_json(event)

        try:
            async for raw in app.state.bus.subscribe():
                await ws.send_text(raw)
        except WebSocketDisconnect:
            return
        except Exception:
            await ws.close(code=1011)

    return app
