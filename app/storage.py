from __future__ import annotations

import abc
import base64
import hashlib


class ObjectStorage(abc.ABC):
    @abc.abstractmethod
    async def put_bytes(self, *, key: str, data: bytes, content_type: str) -> str:  # pragma: no cover
        raise NotImplementedError

    async def health(self) -> bool:
        return True


class InMemoryObjectStorage(ObjectStorage):
    def __init__(self, base_uri: str = "mem://") -> None:
        self._data: dict[str, bytes] = {}
        self._content_type: dict[str, str] = {}
        self._base_uri = base_uri.rstrip("/") + "/"

    async def put_bytes(self, *, key: str, data: bytes, content_type: str) -> str:
        self._data[key] = data
        self._content_type[key] = content_type
        return f"{self._base_uri}{key}"

    def get(self, key: str) -> bytes | None:
        return self._data.get(key)


def make_data_uri_png(data: bytes) -> str:
    b64 = base64.b64encode(data).decode("ascii")
    return f"data:image/png;base64,{b64}"


def stable_key(*parts: str) -> str:
    h = hashlib.sha256("|".join(parts).encode("utf-8")).hexdigest()[:24]
    return h
