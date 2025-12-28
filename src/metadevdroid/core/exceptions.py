"""MetaDevDroid core exception hierarchy.

The core runtime uses a structured exception model with:

- **Error codes** for categorization and programmatic handling.
- **Context propagation** for improved debugging and observability.
- **Cause chaining** to preserve the original exception.

All exceptions ultimately derive from :class:`MetaDevDroidException`.
"""

from __future__ import annotations

import traceback
from enum import Enum
from typing import Any, Dict, Mapping, Optional


class ErrorCode(Enum):
    """Canonical error codes used across MetaDevDroid."""

    UNKNOWN = 1000

    VALIDATION_ERROR = 2000

    CONFIGURATION_ERROR = 3000

    RUNTIME_ERROR = 4000

    AGENT_ERROR = 5000
    AGENT_EXECUTION_ERROR = 5002

    MEMORY_ERROR = 6000

    API_ERROR = 7000


class MetaDevDroidException(Exception):
    """Base exception type for MetaDevDroid.

    Attributes:
        message: Human-readable error message.
        error_code: A stable error code for categorization.
        context: Contextual key/value pairs for debugging.
        cause: Original exception that triggered this error.
        traceback_info: Optional formatted traceback for the cause.
    """

    default_error_code: ErrorCode = ErrorCode.UNKNOWN

    def __init__(
        self,
        message: str,
        *,
        error_code: Optional[ErrorCode] = None,
        context: Optional[Mapping[str, Any]] = None,
        cause: Optional[Exception] = None,
    ) -> None:
        self.message = message
        self.error_code = error_code or self.default_error_code

        merged_context: Dict[str, Any] = {}
        if isinstance(cause, MetaDevDroidException):
            merged_context.update(cause.context)
        if context:
            merged_context.update(dict(context))
        self.context = merged_context

        self.cause = cause
        self.traceback_info = self._format_cause_traceback(cause)

        super().__init__(message)

    @staticmethod
    def _format_cause_traceback(cause: Optional[Exception]) -> Optional[str]:
        if not cause or not cause.__traceback__:
            return None
        return "".join(traceback.format_exception(type(cause), cause, cause.__traceback__))

    def with_context(self, **context: Any) -> "MetaDevDroidException":
        """Return a copy of this exception with additional context."""
        new_context = {**self.context, **context}
        return type(self)(
            self.message,
            error_code=self.error_code,
            context=new_context,
            cause=self.cause,
        )

    def to_dict(self) -> Dict[str, Any]:
        """Serialize the exception for APIs/logging."""
        return {
            "error": self.__class__.__name__,
            "message": self.message,
            "code": self.error_code.value,
            "code_name": self.error_code.name,
            "context": self.context,
            "cause": str(self.cause) if self.cause else None,
        }

    def __str__(self) -> str:  # keep UX friendly; codes go in logs/serialization
        return self.message


class ValidationError(MetaDevDroidException):
    """Raised when data validation fails."""

    default_error_code = ErrorCode.VALIDATION_ERROR


class ConfigurationError(MetaDevDroidException):
    """Raised when configuration is invalid or missing."""

    default_error_code = ErrorCode.CONFIGURATION_ERROR


class MetaDevDroidRuntimeError(MetaDevDroidException):
    """Raised when runtime operations fail."""

    default_error_code = ErrorCode.RUNTIME_ERROR


class AgentError(MetaDevDroidException):
    """Raised when agent operations fail."""

    default_error_code = ErrorCode.AGENT_ERROR


class AgentExecutionError(AgentError):
    """Raised when an agent execution fails."""

    default_error_code = ErrorCode.AGENT_EXECUTION_ERROR


class MemoryError(MetaDevDroidException):
    """Raised when memory operations fail."""

    default_error_code = ErrorCode.MEMORY_ERROR


class APIError(MetaDevDroidException):
    """Raised when API operations fail."""

    default_error_code = ErrorCode.API_ERROR


# Alias for convenience
RuntimeError = MetaDevDroidRuntimeError

