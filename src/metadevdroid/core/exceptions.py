"""Custom exceptions for MetaDevDroid with error codes and context propagation."""

from __future__ import annotations

import sys
import traceback
from enum import Enum
from typing import Any


class ErrorCode(str, Enum):
    """Error codes for MetaDevDroid exceptions."""

    # General errors (MDD-0000 to MDD-0099)
    GENERAL_ERROR = "MDD-0001"
    INTERNAL_ERROR = "MDD-0002"
    TIMEOUT_ERROR = "MDD-0003"

    # Validation errors (MDD-0100 to MDD-0199)
    VALIDATION_FAILED = "MDD-0101"
    SCHEMA_ERROR = "MDD-0102"
    TYPE_ERROR = "MDD-0103"
    MISSING_REQUIRED_FIELD = "MDD-0104"
    CONSTRAINT_VIOLATION = "MDD-0105"

    # Configuration errors (MDD-0200 to MDD-0299)
    CONFIG_MISSING = "MDD-0201"
    CONFIG_INVALID = "MDD-0202"
    CONFIG_PARSE_ERROR = "MDD-0203"
    ENVIRONMENT_ERROR = "MDD-0204"

    # Runtime errors (MDD-0300 to MDD-0399)
    RUNTIME_INITIALIZATION_FAILED = "MDD-0301"
    RESOURCE_NOT_FOUND = "MDD-0302"
    RESOURCE_ALREADY_EXISTS = "MDD-0303"
    OPERATION_FAILED = "MDD-0304"
    OPERATION_CANCELLED = "MDD-0305"

    # Agent errors (MDD-0400 to MDD-0499)
    AGENT_NOT_FOUND = "MDD-0401"
    AGENT_INITIALIZATION_FAILED = "MDD-0402"
    AGENT_EXECUTION_FAILED = "MDD-0403"
    AGENT_TIMEOUT = "MDD-0404"
    TOOL_EXECUTION_FAILED = "MDD-0405"
    LLM_API_ERROR = "MDD-0406"
    CHAIN_EXECUTION_FAILED = "MDD-0407"

    # Memory errors (MDD-0500 to MDD-0599)
    MEMORY_CONNECTION_FAILED = "MDD-0501"
    MEMORY_READ_FAILED = "MDD-0502"
    MEMORY_WRITE_FAILED = "MDD-0503"
    MEMORY_DELETE_FAILED = "MDD-0504"
    MEMORY_SEARCH_FAILED = "MDD-0505"
    VECTOR_STORE_ERROR = "MDD-0506"
    SESSION_CACHE_ERROR = "MDD-0507"

    # Database errors (MDD-0600 to MDD-0699)
    DATABASE_CONNECTION_FAILED = "MDD-0601"
    DATABASE_QUERY_FAILED = "MDD-0602"
    DATABASE_TRANSACTION_FAILED = "MDD-0603"
    DATABASE_MIGRATION_FAILED = "MDD-0604"

    # API errors (MDD-0700 to MDD-0799)
    API_REQUEST_FAILED = "MDD-0701"
    API_RESPONSE_ERROR = "MDD-0702"
    API_RATE_LIMIT_EXCEEDED = "MDD-0703"
    API_AUTHENTICATION_FAILED = "MDD-0704"
    API_AUTHORIZATION_FAILED = "MDD-0705"
    ENDPOINT_NOT_FOUND = "MDD-0706"
    INVALID_REQUEST_PAYLOAD = "MDD-0707"


class ErrorContext:
    """Context information for error debugging."""

    def __init__(
        self,
        operation: str | None = None,
        user_id: str | None = None,
        session_id: str | None = None,
        request_id: str | None = None,
        resource_id: str | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> None:
        self.operation = operation
        self.user_id = user_id
        self.session_id = session_id
        self.request_id = request_id
        self.resource_id = resource_id
        self.metadata = metadata or {}

    def to_dict(self) -> dict[str, Any]:
        """Convert error context to dictionary."""
        context = {}
        if self.operation:
            context["operation"] = self.operation
        if self.user_id:
            context["user_id"] = self.user_id
        if self.session_id:
            context["session_id"] = self.session_id
        if self.request_id:
            context["request_id"] = self.request_id
        if self.resource_id:
            context["resource_id"] = self.resource_id
        if self.metadata:
            context.update(self.metadata)
        return context


class MetaDevDroidException(Exception):
    """Base exception for MetaDevDroid with error codes and context."""

    def __init__(
        self,
        message: str,
        code: ErrorCode = ErrorCode.GENERAL_ERROR,
        details: dict[str, Any] | None = None,
        context: ErrorContext | None = None,
        cause: BaseException | None = None,
    ) -> None:
        self.message = message
        self.code = code
        self.details = details or {}
        self.context = context or ErrorContext()
        self.cause = cause

        # Build full error message
        full_message = f"[{self.code}] {self.message}"
        if self.details:
            full_message += f" | Details: {self.details}"
        if self.context.to_dict():
            full_message += f" | Context: {self.context.to_dict()}"

        super().__init__(full_message)

    def to_dict(self) -> dict[str, Any]:
        """Convert exception to dictionary for API responses."""
        result: dict[str, Any] = {
            "error": {
                "code": self.code.value,
                "message": self.message,
            }
        }
        if self.details:
            result["error"]["details"] = self.details
        if self.context.to_dict():
            result["error"]["context"] = self.context.to_dict()
        if self.cause and sys.version_info >= (3, 11):
            # Python 3.11+ has better exception chaining
            result["error"]["cause"] = str(self.cause)
        return result

    def with_context(self, **kwargs: Any) -> MetaDevDroidException:
        """Return a new exception with additional context."""
        new_context = ErrorContext(
            operation=kwargs.get("operation") or self.context.operation,
            user_id=kwargs.get("user_id") or self.context.user_id,
            session_id=kwargs.get("session_id") or self.context.session_id,
            request_id=kwargs.get("request_id") or self.context.request_id,
            resource_id=kwargs.get("resource_id") or self.context.resource_id,
            metadata={**self.context.metadata, **kwargs.get("metadata", {})},
        )
        return type(self)(
            message=self.message,
            code=self.code,
            details={**self.details, **kwargs.get("details", {})},
            context=new_context,
            cause=self.cause,
        )

    @classmethod
    def from_exception(
        cls,
        exc: BaseException,
        message: str | None = None,
        code: ErrorCode | None = None,
    ) -> MetaDevDroidException:
        """Create a MetaDevDroidException from another exception."""
        return cls(
            message=message or str(exc),
            code=code or ErrorCode.INTERNAL_ERROR,
            cause=exc,
        )


class ValidationError(MetaDevDroidException):
    """Raised when data validation fails."""

    def __init__(
        self,
        message: str,
        field: str | None = None,
        value: Any = None,
        details: dict[str, Any] | None = None,
        context: ErrorContext | None = None,
    ) -> None:
        validation_details = details or {}
        if field:
            validation_details["field"] = field
        if value is not None:
            validation_details["value"] = str(value)

        super().__init__(
            message=message,
            code=ErrorCode.VALIDATION_FAILED,
            details=validation_details,
            context=context,
        )


class ConfigurationError(MetaDevDroidException):
    """Raised when configuration is invalid or missing."""

    def __init__(
        self,
        message: str,
        config_key: str | None = None,
        config_file: str | None = None,
        details: dict[str, Any] | None = None,
        context: ErrorContext | None = None,
    ) -> None:
        config_details = details or {}
        if config_key:
            config_details["config_key"] = config_key
        if config_file:
            config_details["config_file"] = config_file

        code = ErrorCode.CONFIG_MISSING if "missing" in message.lower() else ErrorCode.CONFIG_INVALID
        super().__init__(
            message=message,
            code=code,
            details=config_details,
            context=context,
        )


class RuntimeError(MetaDevDroidException):
    """Raised when runtime operations fail."""

    def __init__(
        self,
        message: str,
        operation: str | None = None,
        resource_id: str | None = None,
        details: dict[str, Any] | None = None,
        context: ErrorContext | None = None,
        cause: BaseException | None = None,
    ) -> None:
        runtime_context = context or ErrorContext()
        if operation:
            runtime_context.operation = operation
        if resource_id:
            runtime_context.resource_id = resource_id

        super().__init__(
            message=message,
            code=ErrorCode.OPERATION_FAILED,
            details=details,
            context=runtime_context,
            cause=cause,
        )


class ResourceNotFoundError(RuntimeError):
    """Raised when a requested resource is not found."""

    def __init__(
        self,
        message: str,
        resource_type: str | None = None,
        resource_id: str | None = None,
        context: ErrorContext | None = None,
    ) -> None:
        details = {}
        if resource_type:
            details["resource_type"] = resource_type

        runtime_context = context or ErrorContext()
        if resource_id:
            runtime_context.resource_id = resource_id

        super().__init__(
            message=message,
            resource_id=resource_id,
            details=details,
            context=runtime_context,
        )
        self.code = ErrorCode.RESOURCE_NOT_FOUND


class ResourceAlreadyExistsError(RuntimeError):
    """Raised when trying to create a resource that already exists."""

    def __init__(
        self,
        message: str,
        resource_type: str | None = None,
        resource_id: str | None = None,
        context: ErrorContext | None = None,
    ) -> None:
        details = {}
        if resource_type:
            details["resource_type"] = resource_type

        runtime_context = context or ErrorContext()
        if resource_id:
            runtime_context.resource_id = resource_id

        super().__init__(
            message=message,
            resource_id=resource_id,
            details=details,
            context=runtime_context,
        )
        self.code = ErrorCode.RESOURCE_ALREADY_EXISTS


class AgentError(MetaDevDroidException):
    """Base exception for agent-related errors."""

    def __init__(
        self,
        message: str,
        agent_id: str | None = None,
        agent_type: str | None = None,
        details: dict[str, Any] | None = None,
        context: ErrorContext | None = None,
        cause: BaseException | None = None,
    ) -> None:
        agent_details = details or {}
        if agent_id:
            agent_details["agent_id"] = agent_id
        if agent_type:
            agent_details["agent_type"] = agent_type

        super().__init__(
            message=message,
            code=ErrorCode.AGENT_EXECUTION_FAILED,
            details=agent_details,
            context=context,
            cause=cause,
        )


class AgentNotFoundError(AgentError):
    """Raised when an agent is not found."""

    def __init__(
        self,
        message: str,
        agent_id: str,
        context: ErrorContext | None = None,
    ) -> None:
        super().__init__(
            message=message,
            agent_id=agent_id,
            context=context,
        )
        self.code = ErrorCode.AGENT_NOT_FOUND


class AgentExecutionError(AgentError):
    """Raised when agent execution fails."""

    def __init__(
        self,
        message: str,
        agent_id: str | None = None,
        task: str | None = None,
        details: dict[str, Any] | None = None,
        context: ErrorContext | None = None,
        cause: BaseException | None = None,
    ) -> None:
        agent_details = details or {}
        if task:
            agent_details["task"] = task

        super().__init__(
            message=message,
            agent_id=agent_id,
            details=agent_details,
            context=context,
            cause=cause,
        )


class MemoryError(MetaDevDroidException):
    """Base exception for memory-related errors."""

    def __init__(
        self,
        message: str,
        memory_type: str | None = None,
        operation: str | None = None,
        details: dict[str, Any] | None = None,
        context: ErrorContext | None = None,
        cause: BaseException | None = None,
    ) -> None:
        memory_details = details or {}
        if memory_type:
            memory_details["memory_type"] = memory_type
        if operation:
            memory_details["operation"] = operation

        super().__init__(
            message=message,
            code=ErrorCode.MEMORY_READ_FAILED,
            details=memory_details,
            context=context,
            cause=cause,
        )


class MemoryConnectionError(MemoryError):
    """Raised when memory system connection fails."""

    def __init__(
        self,
        message: str,
        memory_type: str,
        details: dict[str, Any] | None = None,
        context: ErrorContext | None = None,
        cause: BaseException | None = None,
    ) -> None:
        super().__init__(
            message=message,
            memory_type=memory_type,
            context=context,
            cause=cause,
        )
        self.code = ErrorCode.MEMORY_CONNECTION_FAILED


class DatabaseError(MetaDevDroidException):
    """Raised when database operations fail."""

    def __init__(
        self,
        message: str,
        operation: str | None = None,
        query: str | None = None,
        details: dict[str, Any] | None = None,
        context: ErrorContext | None = None,
        cause: BaseException | None = None,
    ) -> None:
        db_details = details or {}
        if operation:
            db_details["operation"] = operation
        if query:
            db_details["query"] = query

        super().__init__(
            message=message,
            code=ErrorCode.DATABASE_CONNECTION_FAILED,
            details=db_details,
            context=context,
            cause=cause,
        )


class APIError(MetaDevDroidException):
    """Raised when API operations fail."""

    def __init__(
        self,
        message: str,
        status_code: int | None = None,
        endpoint: str | None = None,
        details: dict[str, Any] | None = None,
        context: ErrorContext | None = None,
        cause: BaseException | None = None,
    ) -> None:
        api_details = details or {}
        if status_code:
            api_details["status_code"] = status_code
        if endpoint:
            api_details["endpoint"] = endpoint

        super().__init__(
            message=message,
            code=ErrorCode.API_REQUEST_FAILED,
            details=api_details,
            context=context,
            cause=cause,
        )


def handle_exception(exc: BaseException, logger: Any | None = None) -> MetaDevDroidException:
    """
    Convert any exception to a MetaDevDroidException with appropriate error code.

    Args:
        exc: The exception to handle
        logger: Optional logger to log the exception

    Returns:
        A MetaDevDroidException instance
    """
    # If already a MetaDevDroidException, just return it
    if isinstance(exc, MetaDevDroidException):
        return exc

    # Log the original exception if logger is provided
    if logger:
        logger.error(
            "exception_converted",
            exception_type=type(exc).__name__,
            exception_message=str(exc),
            traceback="".join(traceback.format_exception(type(exc), exc, exc.__traceback__)),
        )

    # Determine error code based on exception type
    match type(exc).__name__:
        case "ValidationError":
            return MetaDevDroidException(
                message=str(exc),
                code=ErrorCode.VALIDATION_FAILED,
                cause=exc,
            )
        case "TimeoutError":
            return MetaDevDroidException(
                message=str(exc),
                code=ErrorCode.TIMEOUT_ERROR,
                cause=exc,
            )
        case "ConnectionError":
            return MetaDevDroidException(
                message=str(exc),
                code=ErrorCode.DATABASE_CONNECTION_FAILED,
                cause=exc,
            )
        case _:
            return MetaDevDroidException(
                message=str(exc),
                code=ErrorCode.INTERNAL_ERROR,
                cause=exc,
            )
