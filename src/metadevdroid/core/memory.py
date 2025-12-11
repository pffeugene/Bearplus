from __future__ import annotations

from abc import ABC, abstractmethod
from threading import RLock
from typing import Any, Dict, Optional

from .exceptions import MemoryOperationError
from .system_state import SystemState


class SharedMemory(ABC):
    """Abstract interface for orchestrator-wide shared memory."""

    SYSTEM_STATE_KEY = "__system_state__"

    def __init__(self) -> None:
        self._lock = RLock()

    @abstractmethod
    def create(self, key: str, value: Any) -> None:
        """Persist a new value for the provided key."""

    @abstractmethod
    def read(self, key: str) -> Any:
        """Fetch a previously stored value."""

    @abstractmethod
    def update(self, key: str, value: Any) -> None:
        """Update an existing value."""

    @abstractmethod
    def delete(self, key: str) -> None:
        """Remove a value from the shared memory store."""

    def get_system_state(self) -> SystemState:
        """Retrieve the top-level system state, bootstrapping when necessary."""
        try:
            state = self.read(self.SYSTEM_STATE_KEY)
        except KeyError as exc:  # pragma: no cover - delegated to implementation
            raise MemoryOperationError("System state is missing") from exc

        if state is None:
            state = SystemState()
            try:
                self.create(self.SYSTEM_STATE_KEY, state)
            except MemoryOperationError:
                self.update(self.SYSTEM_STATE_KEY, state)

        if not isinstance(state, SystemState):
            raise MemoryOperationError("System state must be an instance of SystemState")
        return state

    def write_system_state(self, state: SystemState) -> None:
        with self._lock:
            try:
                self.update(self.SYSTEM_STATE_KEY, state)
            except KeyError:
                self.create(self.SYSTEM_STATE_KEY, state)


class InMemorySharedMemory(SharedMemory):
    """Reference implementation backed by a python dictionary."""

    def __init__(self) -> None:
        super().__init__()
        self._store: Dict[str, Any] = {self.SYSTEM_STATE_KEY: SystemState()}

    def create(self, key: str, value: Any) -> None:
        with self._lock:
            if key in self._store:
                raise MemoryOperationError(f"Key '{key}' already exists")
            self._store[key] = value

    def read(self, key: str) -> Optional[Any]:
        with self._lock:
            return self._store.get(key)

    def update(self, key: str, value: Any) -> None:
        with self._lock:
            self._store[key] = value

    def delete(self, key: str) -> None:
        with self._lock:
            if key in self._store:
                del self._store[key]
