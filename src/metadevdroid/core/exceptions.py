"""Custom exceptions for MetaDevDroid.

This module defines a comprehensive exception hierarchy with:
- Error codes for programmatic error handling
- Error context propagation for debugging
- Severity levels for error handling strategies
"""

from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Any, Self


class ErrorSeverity(str, Enum):
    """Error severity levels for handling strategies."""

    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class ErrorCode(int, Enum):
    """Standardized error codes for MetaDevDroid.

    Error codes are organized by module:
    - 1000-1999: Validation errors
    - 2000-2999: Configuration errors
    - 3000-3999: Runtime errors
    - 4000-4999: Agent errors
    - 5000-5999: Memory errors
    - 6000-6999: API errors
    - 7000-7999: Database errors
    """

    # Validation errors (1000-1999)
    VALIDATION_ERROR = 1000
    VALIDATION_MISSING_FIELD = 1001
    VALIDATION_INVALID_FORMAT = 1002
    VALIDATION_OUT_OF_RANGE = 1003
    VALIDATION_TYPE_MISMATCH = 1004

    # Configuration errors (2000-2999)
    CONFIG_ERROR = 2000
    CONFIG_MISSING = 2001
    CONFIG_INVALID = 2002
    CONFIG_ENV_VAR = 2003
    CONFIG_FILE_NOT_FOUND = 2004
    CONFIG_PARSE_ERROR = 2005

    # Runtime errors (3000-3999)
    RUNTIME_ERROR = 3000
    RUNTIME_INITIALIZATION = 3001
    RUNTIME_SHUTDOWN = 3002
    RUNTIME_TIMEOUT = 3003
    RUNTIME_CANCELLED = 3004
    RUNTIME_RESOURCE_EXHAUSTED = 3005

    # Agent errors (4000-4999)
    AGENT_ERROR = 4000
    AGENT_INITIALIZATION = 4001
    AGENT_EXECUTION = 4002
    AGENT_TIMEOUT = 4003
    AGENT_MEMORY_LIMIT = 4004
    AGENT_INVALID_TOOL = 4005
    AGENT_TOOL_EXECUTION = 4006

    # Memory errors (5000-5999)
    MEMORY_ERROR = 5000
    MEMORY_VECTOR_STORE = 5001
    MEMORY_SESSION_CACHE = 5002
    MEMORY_RAG = 5003
    MEMORY_PERSISTENCE = 5004
    MEMORY_QUERY = 5005

    # API errors (6000-6999)
    API_ERROR = 6000
    API_REQUEST_VALIDATION = 6001
    API_RESPONSE_ERROR = 6002
    API_RATE_LIMIT = 6003
    API_AUTHENTICATION = 6004
    API_AUTHORIZATION = 6005
    API_NOT_FOUND = 6006
    API_INTERNAL_ERROR = 6007

    # Database errors (7000-7999)
    DATABASE_ERROR = 7000
    DATABASE_CONNECTION = 7001
    DATABASE_QUERY = 7002
    DATABASE_MIGRATION = 7003
    DATABASE_INTEGRITY = 7004


class ErrorContext:
    """Context information for error tracking and debugging.

    Attributes:
        timestamp: When the error occurred
        request_id: Associated request ID for distributed tracing
        session_id: Associated session ID
        operation_id: Unique identifier for the operation
        user_id: Associated user ID if available
        component: Component where the error originated
        function: Function where the error occurred
        additional_info: Any additional contextual information
    """

    __slots__ = (
        "timestamp",
        "request_id",
        "session_id",
        "operation_id",
        "user_id",
        "component",
        "function",
        "additional_info",
    )

    def __init__(
        self,
        request_id: str | None = None,
        session_id: str | None = None,
        operation_id: str | None = None,
        user_id: str | None = None,
        component: str | None = None,
        function: str | None = None,
        additional_info: dict[str, Any] | None = None,
    ) -> None:
        self.timestamp = datetime.utcnow()
        self.request_id = request_id
        self.session_id = session_id
        self.operation_id = operation_id
        self.user_id = user_id
        self.component = component
        self.function = function
        self.additional_info = additional_info or {}

    def to_dict(self) -> dict[str, Any]:
        """Convert context to dictionary for serialization."""
        return {
            "timestamp": self.timestamp.isoformat(),
            "request_id": self.request_id,
            "session_id": self.session_id,
            "operation_id": self.operation_id,
            "user_id": self.user_id,
            "component": self.component,
            "function": self.function,
            "additional_info": self.additional_info,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Self:
        """Create context from dictionary."""
        data = data.copy()
        if "timestamp" in data:
            if isinstance(data["timestamp"], str):
                data["timestamp"] = datetime.fromisoformat(data["timestamp"])
            # timestamp is auto-generated, so remove it from data
            data.pop("timestamp", None)
        return cls(**data)


class MetaDevDroidException(Exception):
    """Base exception for MetaDevDroid.

    All MetaDevDroid exceptions inherit from this class. It provides:
    - Descriptive error messages
    - Standardized error codes
    - Error severity levels
    - Context propagation for debugging
    - Chained exception support

    Attributes:
        message: Human-readable error message
        error_code: Standardized error code
        severity: Error severity level
        context: Error context information
        details: Additional error details
        cause: Underlying exception that caused this error
    """

    def __init__(
        self,
        message: str,
        error_code: ErrorCode | int = ErrorCode.RUNTIME_ERROR,
        severity: ErrorSeverity = ErrorSeverity.MEDIUM,
        context: ErrorContext | dict[str, Any] | None = None,
        details: dict[str, Any] | None = None,
        cause: Exception | None = None,
    ) -> None:
        """Initialize exception with full error information.

        Args:
            message: Human-readable error message
            error_code: Standardized error code (defaults to RUNTIME_ERROR)
            severity: Error severity level (defaults to MEDIUM)
            context: Error context for debugging
            details: Additional error details
            cause: Underlying exception that caused this error
        """
        self.message = message
        self.error_code = ErrorCode(error_code) if isinstance(error_code, int) else error_code
        self.severity = severity
        self.details = details or {}

        if isinstance(context, dict):
            self.context = ErrorContext(**context)
        else:
            self.context = context

        self.cause = cause

        if cause:
            self.__cause__ = cause

        super().__init__(self.message)

    def __str__(self) -> str:
        """Return formatted error message with code."""
        return f"[{self.error_code.name}] {self.message}"

    def __repr__(self) -> str:
        """Return detailed representation for debugging."""
        return (
            f"{self.__class__.__name__}("
            f"message={self.message!r}, "
            f"error_code={self.error_code!r}, "
            f"severity={self.severity!r}, "
            f"context={self.context!r}, "
            f"details={self.details!r})"
        )

    def to_dict(self) -> dict[str, Any]:
        """Convert exception to dictionary for serialization."""
        return {
            "type": self.__class__.__name__,
            "message": self.message,
            "error_code": self.error_code.value,
            "error_code_name": self.error_code.name,
            "severity": self.severity.value,
            "context": self.context.to_dict() if self.context else None,
            "details": self.details,
            "cause": str(self.cause) if self.cause else None,
        }

    def with_context(
        self,
        request_id: str | None = None,
        session_id: str | None = None,
        operation_id: str | None = None,
        user_id: str | None = None,
        component: str | None = None,
        function: str | None = None,
        **additional_info: Any,
    ) -> Self:
        """Create a new exception with additional context.

        This is useful for adding context at higher levels of the call stack
        while preserving the original error information.

        Args:
            request_id: Associated request ID for distributed tracing
            session_id: Associated session ID
            operation_id: Unique identifier for the operation
            user_id: Associated user ID if available
            component: Component where the error originated
            function: Function where the error occurred
            **additional_info: Any additional contextual information

        Returns:
            New exception instance with merged context
        """
        new_context = ErrorContext(
            request_id=request_id or (self.context.request_id if self.context else None),
            session_id=session_id or (self.context.session_id if self.context else None),
            operation_id=operation_id or (self.context.operation_id if self.context else None),
            user_id=user_id or (self.context.user_id if self.context else None),
            component=component or (self.context.component if self.context else None),
            function=function or (self.context.function if self.context else None),
        )

        # Merge additional info
        merged_additional = self.context.additional_info.copy() if self.context else {}
        merged_additional.update(additional_info)
        new_context.additional_info = merged_additional

        # Create a new instance of the same class using the base class __init__
        # This avoids issues with subclass __init__ signatures
        new_exc = MetaDevDroidException.__new__(self.__class__)
        new_exc.message = self.message
        new_exc.error_code = self.error_code
        new_exc.severity = self.severity
        new_exc.details = self.details.copy()
        new_exc.context = new_context
        new_exc.cause = self.cause

        return new_exc


class ValidationError(MetaDevDroidException):
    """Raised when data validation fails.

    This exception is used when input data fails validation checks,
    such as missing required fields, invalid formats, or out-of-range values.

    Attributes:
        field: The field that failed validation
        value: The invalid value
        constraint: The constraint that was violated
    """

    def __init__(
        self,
        message: str,
        field: str | None = None,
        value: Any = None,
        constraint: str | None = None,
        context: ErrorContext | dict[str, Any] | None = None,
        details: dict[str, Any] | None = None,
        **kwargs: Any,
    ) -> None:
        merged_details = details.copy() if details else {}
        if field is not None:
            merged_details["field"] = field
        if value is not None:
            merged_details["value"] = repr(value)
        if constraint is not None:
            merged_details["constraint"] = constraint

        super().__init__(
            message=message,
            error_code=ErrorCode.VALIDATION_ERROR,
            severity=ErrorSeverity.MEDIUM,
            context=context,
            details=merged_details,
        )


class ConfigurationError(MetaDevDroidException):
    """Raised when configuration is invalid or missing.

    This exception is used when configuration loading fails,
    including missing config files, invalid values, or environment
    variable issues.
    """

    def __init__(
        self,
        message: str,
        config_key: str | None = None,
        config_source: str | None = None,
        context: ErrorContext | dict[str, Any] | None = None,
        details: dict[str, Any] | None = None,
    ) -> None:
        merged_details = details.copy() if details else {}
        if config_key is not None:
            merged_details["config_key"] = config_key
        if config_source is not None:
            merged_details["config_source"] = config_source

        super().__init__(
            message=message,
            error_code=ErrorCode.CONFIG_ERROR,
            severity=ErrorSeverity.HIGH,
            context=context,
            details=merged_details,
        )


class RuntimeError(MetaDevDroidException):
    """Raised when a runtime error occurs.

    This is a general-purpose exception for runtime errors that don't
    fit into more specific categories.
    """

    def __init__(
        self,
        message: str,
        context: ErrorContext | dict[str, Any] | None = None,
        **kwargs: Any,
    ) -> None:
        super().__init__(
            message=message,
            error_code=ErrorCode.RUNTIME_ERROR,
            severity=ErrorSeverity.MEDIUM,
            context=context,
            **kwargs,
        )


class AgentError(MetaDevDroidException):
    """Raised when an agent operation fails.

    This exception covers various agent-related errors including
    initialization failures, execution errors, and tool issues.
    """

    def __init__(
        self,
        message: str,
        agent_name: str | None = None,
        tool_name: str | None = None,
        context: ErrorContext | dict[str, Any] | None = None,
        **kwargs: Any,
    ) -> None:
        details = kwargs.pop("details", {}) or {}
        if agent_name is not None:
            details["agent_name"] = agent_name
        if tool_name is not None:
            details["tool_name"] = tool_name

        super().__init__(
            message=message,
            error_code=ErrorCode.AGENT_ERROR,
            severity=ErrorSeverity.HIGH,
            context=context,
            details=details,
            **kwargs,
        )


class MemoryError(MetaDevDroidException):
    """Raised when a memory operation fails.

    This exception covers errors related to vector stores, session
    caching, and RAG operations.
    """

    def __init__(
        self,
        message: str,
        memory_type: str | None = None,
        operation: str | None = None,
        context: ErrorContext | dict[str, Any] | None = None,
        **kwargs: Any,
    ) -> None:
        details = kwargs.pop("details", {}) or {}
        if memory_type is not None:
            details["memory_type"] = memory_type
        if operation is not None:
            details["operation"] = operation

        super().__init__(
            message=message,
            error_code=ErrorCode.MEMORY_ERROR,
            severity=ErrorSeverity.HIGH,
            context=context,
            details=details,
            **kwargs,
        )


class APIError(MetaDevDroidException):
    """Raised when an API operation fails.

    This exception covers API request/response errors, authentication,
    authorization, and rate limiting.
    """

    def __init__(
        self,
        message: str,
        status_code: int | None = None,
        endpoint: str | None = None,
        method: str | None = None,
        context: ErrorContext | dict[str, Any] | None = None,
        **kwargs: Any,
    ) -> None:
        details = kwargs.pop("details", {}) or {}
        if status_code is not None:
            details["status_code"] = status_code
        if endpoint is not None:
            details["endpoint"] = endpoint
        if method is not None:
            details["method"] = method

        super().__init__(
            message=message,
            error_code=ErrorCode.API_ERROR,
            severity=ErrorSeverity.MEDIUM,
            context=context,
            details=details,
            **kwargs,
        )


class DatabaseError(MetaDevDroidException):
    """Raised when a database operation fails.

    This exception covers database connection issues, query errors,
    and migration failures.
    """

    def __init__(
        self,
        message: str,
        operation: str | None = None,
        table: str | None = None,
        query: str | None = None,
        context: ErrorContext | dict[str, Any] | None = None,
        **kwargs: Any,
    ) -> None:
        details = kwargs.pop("details", {}) or {}
        if operation is not None:
            details["operation"] = operation
        if table is not None:
            details["table"] = table
        if query is not None:
            details["query"] = query

        super().__init__(
            message=message,
            error_code=ErrorCode.DATABASE_ERROR,
            severity=ErrorSeverity.HIGH,
            context=context,
            details=details,
            **kwargs,
        )


def wrap_exception(
    exc: Exception,
    message: str,
    error_code: ErrorCode | int | None = None,
    severity: ErrorSeverity | None = None,
    context: ErrorContext | dict[str, Any] | None = None,
    details: dict[str, Any] | None = None,
) -> MetaDevDroidException:
    """Wrap a generic exception in a MetaDevDroid exception.

    This helper function converts standard Python exceptions into
    MetaDevDroid exceptions while preserving the original error information.

    Args:
        exc: The original exception to wrap
        message: New message for the wrapped exception
        error_code: Error code to use (defaults to RUNTIME_ERROR)
        severity: Severity level to use
        context: Error context to add
        details: Additional details to include

    Returns:
        A MetaDevDroidException wrapping the original exception
    """
    if isinstance(exc, MetaDevDroidException):
        # Already a MetaDevDroid exception, just update the message
        return exc.__class__(
            message=message,
            error_code=error_code or exc.error_code,
            severity=severity or exc.severity,
            context=context or exc.context,
            details={**(exc.details or {}), **(details or {})},
            cause=exc.cause or exc,
        )

    # Wrap a standard exception
    return MetaDevDroidException(
        message=message,
        error_code=error_code or ErrorCode.RUNTIME_ERROR,
        severity=severity or ErrorSeverity.MEDIUM,
        context=context,
        details=details,
        cause=exc,
    )
