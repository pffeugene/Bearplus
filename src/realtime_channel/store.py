from __future__ import annotations

import json
import threading
from abc import ABC, abstractmethod
from multiprocessing import shared_memory
from multiprocessing.shared_memory import ShareableList
from typing import Any


class EventStore(ABC):
    @abstractmethod
    def append(self, event_json: str) -> int:
        raise NotImplementedError

    @abstractmethod
    def list_since(self, since_seq: int) -> list[dict[str, Any]]:
        raise NotImplementedError

    @abstractmethod
    def latest_seq(self) -> int:
        raise NotImplementedError


class InMemoryEventStore(EventStore):
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._events: list[dict[str, Any]] = []
        self._latest_seq = 0

    def append(self, event_json: str) -> int:
        payload = json.loads(event_json)
        with self._lock:
            self._latest_seq += 1
            payload["seq"] = self._latest_seq
            self._events.append(payload)
            return self._latest_seq

    def list_since(self, since_seq: int) -> list[dict[str, Any]]:
        with self._lock:
            return [e for e in self._events if int(e.get("seq", 0)) > since_seq]

    def latest_seq(self) -> int:
        with self._lock:
            return self._latest_seq


class SharedMemoryEventStore(EventStore):
    """Ring buffer of JSON events stored in shared memory.

    Backed by multiprocessing.shared_memory.ShareableList for cross-process replay.

    Layout:
      - index 0: latest seq (int)
      - indices 1..capacity: JSON strings
    """

    def __init__(
        self,
        *,
        name: str = "realtime_events",
        capacity: int = 500,
        max_event_chars: int = 16_384,
        create: bool = True,
    ) -> None:
        if capacity < 1:
            raise ValueError("capacity must be >= 1")
        if max_event_chars < 256:
            raise ValueError("max_event_chars must be >= 256")

        self.name = name
        self.capacity = capacity
        self.max_event_chars = max_event_chars
        self._lock = threading.Lock()

        if create:
            try:
                self._list = ShareableList(name=name)
            except FileNotFoundError:
                placeholder = " " * max_event_chars
                initial = [0] + [placeholder for _ in range(capacity)]
                self._list = ShareableList(initial, name=name)
        else:
            self._list = ShareableList(name=name)

    def close(self) -> None:
        self._list.shm.close()

    def unlink(self) -> None:
        try:
            self._list.shm.unlink()
        except FileNotFoundError:
            return

    def latest_seq(self) -> int:
        with self._lock:
            return int(self._list[0])

    def append(self, event_json: str) -> int:
        payload = json.loads(event_json)
        with self._lock:
            latest = int(self._list[0])
            seq = latest + 1
            payload["seq"] = seq
            idx = ((seq - 1) % self.capacity) + 1
            self._list[0] = seq

            raw = json.dumps(payload, separators=(",", ":"), ensure_ascii=False)
            if len(raw) > self.max_event_chars:
                raise ValueError("event too large for shared memory store")

            self._list[idx] = raw
            return seq

    def list_since(self, since_seq: int) -> list[dict[str, Any]]:
        with self._lock:
            latest = int(self._list[0])
            start = max(since_seq + 1, latest - self.capacity + 1)
            out: list[dict[str, Any]] = []
            for seq in range(start, latest + 1):
                idx = ((seq - 1) % self.capacity) + 1
                raw = self._list[idx]
                if not raw or not str(raw).strip():
                    continue
                try:
                    payload = json.loads(raw)
                except json.JSONDecodeError:
                    continue
                if int(payload.get("seq", -1)) != seq:
                    continue
                if seq > since_seq:
                    out.append(payload)
            return out


def safe_unlink_shared_memory(name: str) -> None:
    try:
        shm = shared_memory.SharedMemory(name=name)
    except FileNotFoundError:
        return
    shm.close()
    try:
        shm.unlink()
    except FileNotFoundError:
        return
