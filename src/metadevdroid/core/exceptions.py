"""Custom exceptions for MetaDevDroid."""


class MetaDevDroidException(Exception):
    """Base exception for MetaDevDroid."""

    def __init__(self, message: str, details: dict | None = None) -> None:
        """Initialize exception with message and optional details."""
        self.message = message
        self.details = details or {}
        super().__init__(self.message)


class ValidationError(MetaDevDroidException):
    """Raised when data validation fails."""


class ConfigurationError(MetaDevDroidException):
    """Raised when configuration is invalid or missing."""


class AgentExecutionError(MetaDevDroidException):
    """Raised when agent execution fails."""


class MemoryError(MetaDevDroidException):
    """Raised when memory operations fail."""


class DatabaseError(MetaDevDroidException):
    """Raised when database operations fail."""


class APIError(MetaDevDroidException):
    """Raised when API operations fail."""