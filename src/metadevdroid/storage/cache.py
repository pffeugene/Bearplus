from __future__ import annotations

import os
from dataclasses import dataclass, field
from typing import Dict, Optional, Protocol


class Cache(Protocol):
    def get(self, key: str) -> Optional[str]:  # pragma: no cover
        ...

    def set(self, key: str, value: str, *, ex_seconds: int | None = None) -> None:  # pragma: no cover
        ...


@dataclass
class InMemoryCache:
    _data: Dict[str, str] = field(default_factory=dict)

    def get(self, key: str) -> Optional[str]:
        return self._data.get(key)

    def set(self, key: str, value: str, *, ex_seconds: int | None = None) -> None:
        self._data[key] = value


@dataclass
class RedisCache:
    url: str

    def __post_init__(self) -> None:
        try:
            import redis  # type: ignore
        except Exception as e:  # pragma: no cover
            raise RuntimeError("redis package is required for RedisCache") from e

        self._client = redis.Redis.from_url(self.url, decode_responses=True)

    def get(self, key: str) -> Optional[str]:
        return self._client.get(key)

    def set(self, key: str, value: str, *, ex_seconds: int | None = None) -> None:
        self._client.set(name=key, value=value, ex=ex_seconds)


def default_cache() -> Cache:
    url = os.getenv("METADEVDROID_REDIS_URL")
    if url:
        try:
            return RedisCache(url=url)
        except Exception:
            return InMemoryCache()
    return InMemoryCache()
