"""Shared memory for orchestration context."""
from typing import Any


class SharedMemory:
    """Shared memory store for inter-agent communication."""

    def __init__(self):
        """Initialize shared memory."""
        self.data: dict[str, Any] = {}

    def set(self, key: str, value: Any) -> None:
        """Set value in memory.

        Args:
            key: Memory key
            value: Value to store
        """
        self.data[key] = value

    def get(self, key: str, default: Any = None) -> Any:
        """Get value from memory.

        Args:
            key: Memory key
            default: Default value if key not found

        Returns:
            Stored value or default
        """
        return self.data.get(key, default)

    def delete(self, key: str) -> bool:
        """Delete value from memory.

        Args:
            key: Memory key

        Returns:
            True if deleted, False if not found
        """
        if key in self.data:
            del self.data[key]
            return True
        return False

    def clear(self) -> None:
        """Clear all memory."""
        self.data.clear()

    def get_all(self) -> dict[str, Any]:
        """Get all memory data.

        Returns:
            Dictionary of all stored data
        """
        return self.data.copy()

    def update(self, data: dict[str, Any]) -> None:
        """Update memory with multiple values.

        Args:
            data: Dictionary of key-value pairs to store
        """
        self.data.update(data)
