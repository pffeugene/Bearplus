from __future__ import annotations

import asyncio
import logging

import httpx
import redis.asyncio as redis

logger = logging.getLogger(__name__)


class MemoryLayer:
    def __init__(self, *, redis_url: str, chroma_url: str, ollama_url: str) -> None:
        self._redis_url = redis_url
        self._chroma_url = chroma_url
        self._ollama_url = ollama_url
        self.redis: redis.Redis | None = None

    async def start(self) -> None:
        self.redis = redis.from_url(
            self._redis_url,
            decode_responses=True,
            socket_connect_timeout=1,
            socket_timeout=1,
        )
        try:
            await self.redis.ping()
        except Exception:
            logger.warning("Redis not reachable at startup (%s)", self._redis_url, exc_info=True)

        async with httpx.AsyncClient(timeout=2) as client:
            await self._check_http(client, self._chroma_url, "/api/v1/heartbeat", "Chroma")
            await self._check_http(client, self._ollama_url, "/api/tags", "Ollama")

    async def stop(self) -> None:
        if self.redis is not None:
            try:
                await self.redis.close()
            except Exception:
                logger.warning("Failed to close Redis client", exc_info=True)
        self.redis = None
        await asyncio.sleep(0)

    async def _check_http(
        self, client: httpx.AsyncClient, base_url: str, path: str, label: str
    ) -> None:
        try:
            r = await client.get(f"{base_url.rstrip('/')}{path}")
            if r.status_code >= 400:
                logger.info("%s responded with status=%s", label, r.status_code)
        except Exception:
            logger.info("%s not reachable at startup (%s)", label, base_url, exc_info=True)
