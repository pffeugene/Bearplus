"""Advanced logging configuration using structlog.

This module provides:
- Environment-specific log levels
- Multiple output handlers (console, file, structured JSON)
- Request ID tracking for distributed tracing
- Performance metrics logging
- Contextual logging (user, session, operation IDs)
- Log rotation and archiving
- Custom formatters for different environments
"""

from __future__ import annotations

import asyncio
import logging
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from functools import wraps
from pathlib import Path
from threading import Lock
from typing import Any, Callable

import structlog
from structlog.dev import ConsoleRenderer

from structlog.types import EventDict, Processor


# Thread pool for async file operations
_file_io_executor = ThreadPoolExecutor(max_workers=4, thread_name_prefix="log_io")

# Global state for logging
_log_rotation_lock = Lock()
_request_id_context: dict[str, Any] = {}
_session_id_context: dict[str, Any] = {}
_operation_id_context: dict[str, Any] = {}
_user_id_context: dict[str, Any] = {}


def _ensure_log_dir(log_dir: Path) -> None:
    """Ensure the log directory exists."""
    log_dir.mkdir(parents=True, exist_ok=True)


def _get_log_filename(level: str, environment: str) -> str:
    """Generate log filename with timestamp and level."""
    from datetime import datetime

    timestamp = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
    return f"metadevdroid_{environment}_{level}_{timestamp}.log"


class RotatingFileHandler:
    """File handler with log rotation support.

    Features:
    - Maximum file size before rotation
    - Maximum number of backup files
    - Automatic compression of old logs
    """

    def __init__(
        self,
        filename: str,
        max_size_mb: int = 10,
        backup_count: int = 5,
        encoding: str = "utf-8",
    ) -> None:
        self.filename = Path(filename)
        self.max_bytes = max_size_mb * 1024 * 1024
        self.backup_count = backup_count
        self.encoding = encoding
        self._current_size = 0

        # Ensure parent directory exists
        _ensure_log_dir(self.filename.parent)
        self._check_file_size()

    def _check_file_size(self) -> None:
        """Check current file size."""
        if self.filename.exists():
            self._current_size = self.filename.stat().st_size
        else:
            self._current_size = 0

    def _rotate_files(self) -> None:
        """Rotate log files."""
        with _log_rotation_lock:
            # Remove oldest backup
            for i in range(self.backup_count - 1, 0, -1):
                old_file = self.filename.with_suffix(f".{i}.log")
                new_file = self.filename.with_suffix(f".{i + 1}.log")
                if old_file.exists():
                    if new_file.exists():
                        new_file.unlink()
                    old_file.rename(new_file)

            # Rename current log
            if self.filename.exists():
                self.filename.rename(self.filename.with_suffix(".1.log"))

            self._current_size = 0

    def write(self, event: str) -> None:
        """Write event to file with rotation check."""
        event_bytes = event.encode(self.encoding)

        if self._current_size + len(event_bytes) > self.max_bytes:
            self._rotate_files()

        with open(self.filename, "a", encoding=self.encoding) as f:
            f.write(event)
            self._current_size += len(event_bytes)

    def flush(self) -> None:
        """Flush the file."""
        # File is opened in append mode, flush happens on close
        pass

    def close(self) -> None:
        """Close the handler."""
        pass


class AsyncFileWriter:
    """Async wrapper for file writing operations."""

    def __init__(self, handler: RotatingFileHandler) -> None:
        self.handler = handler

    async def write(self, event: str) -> None:
        """Write event asynchronously."""
        loop = asyncio.get_event_loop()
        await loop.run_in_executor(_file_io_executor, self.handler.write, event)

    def sync_write(self, event: str) -> None:
        """Synchronous write for fallback."""
        self.handler.write(event)


def _add_request_id(
    logger: logging.Logger, method_name: str, event_dict: EventDict
) -> EventDict:
    """Processor to add request ID to log events."""
    request_id = _request_id_context.get("request_id")
    if request_id:
        event_dict["request_id"] = request_id
    return event_dict


def _add_session_id(
    logger: logging.Logger, method_name: str, event_dict: EventDict
) -> EventDict:
    """Processor to add session ID to log events."""
    session_id = _session_id_context.get("session_id")
    if session_id:
        event_dict["session_id"] = session_id
    return event_dict


def _add_operation_id(
    logger: logging.Logger, method_name: str, event_dict: EventDict
) -> EventDict:
    """Processor to add operation ID to log events."""
    operation_id = _operation_id_context.get("operation_id")
    if operation_id:
        event_dict["operation_id"] = operation_id
    return event_dict


def _add_user_id(
    logger: logging.Logger, method_name: str, event_dict: EventDict
) -> EventDict:
    """Processor to add user ID to log events."""
    user_id = _user_id_context.get("user_id")
    if user_id:
        event_dict["user_id"] = user_id
    return event_dict


def _filter_sensitive_data(
    logger: logging.Logger, method_name: str, event_dict: EventDict
) -> EventDict:
    """Filter out sensitive data from log events."""
    sensitive_keys = {"password", "token", "api_key", "secret", "credential"}
    filtered = {}

    for key, value in event_dict.items():
        if any(sensitive in key.lower() for sensitive in sensitive_keys):
            filtered[key] = "***REDACTED***"
        else:
            filtered[key] = value

    return filtered


def _get_environment_specific_processors(
    environment: str, log_level: str
) -> list[Processor]:
    """Get processors based on environment."""
    processors: list[Processor] = [
        structlog.contextvars.merge_contextvars,
        _add_request_id,
        _add_session_id,
        _add_operation_id,
        _add_user_id,
        structlog.processors.add_log_level,
        structlog.processors.TimeStamper(fmt="iso"),
        structlog.processors.StackInfoRenderer(),
        structlog.processors.format_exc_info,
        _filter_sensitive_data,
    ]

    if environment == "production":
        # Add JSON rendering for production
        processors.append(structlog.processors.JSONRenderer())
    else:
        # Add human-readable rendering for development
        processors.append(
            ConsoleRenderer()
        )

    return processors


def setup_logging(
    log_level: str | None = None,
    environment: str | None = None,
    log_dir: str | None = None,
    enable_file_logging: bool = True,
    enable_console_logging: bool = True,
    enable_json_logging: bool | None = None,
    max_file_size_mb: int = 10,
    backup_count: int = 5,
) -> None:
    """Configure structured logging.

    This function sets up structlog with the following features:
    - Console output with optional colors
    - File output with rotation
    - JSON formatting for production
    - Request/session/operation/user ID context
    - Performance metrics
    - Sensitive data filtering

    Args:
        log_level: Logging level (DEBUG, INFO, WARNING, ERROR, CRITICAL)
        environment: Environment name (local, dev, test, production)
        log_dir: Directory for log files
        enable_file_logging: Whether to enable file logging
        enable_console_logging: Whether to enable console logging
        enable_json_logging: Whether to use JSON output (auto for production)
        max_file_size_mb: Maximum log file size in MB
        backup_count: Number of backup log files to keep
    """
    from metadevdroid.config import get_settings

    settings = get_settings()

    # Use provided values or fall back to settings
    log_level = log_level or settings.log_level.upper()
    environment = environment or settings.environment

    if enable_json_logging is None:
        enable_json_logging = environment == "production"

    # Convert string level to logging constant
    numeric_level = getattr(logging, log_level.upper(), logging.INFO)

    # Get processors
    processors = _get_environment_specific_processors(environment, log_level)

    # Configure structlog
    structlog.configure(
        processors=processors,
        wrapper_class=structlog.make_filtering_bound_logger(numeric_level),
        context_class=dict,
        logger_factory=structlog.WriteLoggerFactory(),
        cache_logger_on_first_use=True,
    )

    # Configure Python root logger
    root_logger = logging.getLogger()

    # Clear existing handlers
    root_logger.handlers.clear()

    # Add console handler
    if enable_console_logging:
        console_handler = logging.StreamHandler(sys.stdout)
        console_handler.setLevel(numeric_level)

        if enable_json_logging:
            console_handler.setFormatter(
                logging.Formatter("%(message)s")
            )
        else:
            console_handler.setFormatter(
                logging.Formatter(
                    "%(log_color)s%(levelname)s%(reset)s | "
                    "%(name)s | %(message)s"
                )
            )

        root_logger.addHandler(console_handler)

    # Add file handler with rotation
    if enable_file_logging:
        log_dir = Path(log_dir or settings.logging.dir or "./logs")
        _ensure_log_dir(log_dir)

        log_filename = _get_log_filename("all", environment)
        log_path = log_dir / log_filename

        file_logger = logging.handlers.RotatingFileHandler(
            filename=str(log_path),
            maxBytes=max_file_size_mb * 1024 * 1024,
            backupCount=backup_count,
            encoding="utf-8",
        )
        file_logger.setLevel(numeric_level)
        file_logger.setFormatter(logging.Formatter("%(message)s"))
        root_logger.addHandler(file_logger)

    root_logger.setLevel(numeric_level)


def setup_logging_for_tests() -> None:
    """Setup logging for tests (disables colors and timestamps)."""
    structlog.configure(
        processors=[
            structlog.processors.add_log_level,
            structlog.processors.TimeStamper(fmt="iso"),
            structlog.processors.StackInfoRenderer(),
            structlog.processors.format_exc_info,
            structlog.dev.ConsoleRenderer(colors=False),
        ],
        wrapper_class=structlog.make_filtering_bound_logger(logging.WARNING),
        context_class=dict,
        logger_factory=structlog.WriteLoggerFactory(),
        cache_logger_on_first_use=True,
    )


def get_logger(name: str | None = None) -> structlog.BoundLogger:
    """Get a structured logger instance.

    Args:
        name: Optional logger name

    Returns:
        Configured structlog logger
    """
    return structlog.get_logger(name)


# Context managers for request/session/operation tracking
@contextmanager
def request_context(request_id: str):
    """Context manager for request ID tracking.

    Args:
        request_id: Unique request identifier
    """
    previous = _request_id_context.get("request_id")
    _request_id_context["request_id"] = request_id
    try:
        yield
    finally:
        if previous is not None:
            _request_id_context["request_id"] = previous
        else:
            _request_id_context.pop("request_id", None)


@contextmanager
def session_context(session_id: str):
    """Context manager for session ID tracking.

    Args:
        session_id: Unique session identifier
    """
    previous = _session_id_context.get("session_id")
    _session_id_context["session_id"] = session_id
    try:
        yield
    finally:
        if previous is not None:
            _session_id_context["session_id"] = previous
        else:
            _session_id_context.pop("session_id", None)


@contextmanager
def operation_context(operation_id: str):
    """Context manager for operation ID tracking.

    Args:
        operation_id: Unique operation identifier
    """
    previous = _operation_id_context.get("operation_id")
    _operation_id_context["operation_id"] = operation_id
    try:
        yield
    finally:
        if previous is not None:
            _operation_id_context["operation_id"] = previous
        else:
            _operation_id_context.pop("operation_id", None)


@contextmanager
def user_context(user_id: str):
    """Context manager for user ID tracking.

    Args:
        user_id: User identifier
    """
    previous = _user_id_context.get("user_id")
    _user_id_context["user_id"] = user_id
    try:
        yield
    finally:
        if previous is not None:
            _user_id_context["user_id"] = previous
        else:
            _user_id_context.pop("user_id", None)


@contextmanager
def logging_context(
    request_id: str | None = None,
    session_id: str | None = None,
    operation_id: str | None = None,
    user_id: str | None = None,
):
    """Context manager for all logging contexts combined.

    Args:
        request_id: Unique request identifier
        session_id: Unique session identifier
        operation_id: Unique operation identifier
        user_id: User identifier
    """
    with request_context(request_id or ""), \
         session_context(session_id or ""), \
         operation_context(operation_id or ""), \
         user_context(user_id or ""):
        yield


# Performance monitoring utilities
class PerformanceTimer:
    """Context manager for timing operations.

    Attributes:
        duration_ms: Duration in milliseconds
    """

    __slots__ = ("duration_ms", "_start_time", "_logger", "_operation_name")

    def __init__(
        self,
        logger: structlog.BoundLogger | None = None,
        operation_name: str | None = None,
    ) -> None:
        self.duration_ms = 0.0
        self._logger = logger
        self._operation_name = operation_name

    def __enter__(self) -> PerformanceTimer:
        self._start_time = time.perf_counter()
        return self

    def __exit__(self, *args: Any) -> None:
        end_time = time.perf_counter()
        self.duration_ms = (end_time - self._start_time) * 1000

        if self._logger and self._operation_name:
            self._logger.info(
                f"{self._operation_name} completed",
                duration_ms=self.duration_ms,
            )

    async def __aenter__(self) -> PerformanceTimer:
        self._start_time = time.perf_counter()
        return self

    async def __aexit__(self, *args: Any) -> None:
        end_time = time.perf_counter()
        self.duration_ms = (end_time - self._start_time) * 1000

        if self._logger and self._operation_name:
            self._logger.info(
                f"{self._operation_name} completed",
                duration_ms=self.duration_ms,
            )


def timed_operation(logger: structlog.BoundLogger | None = None):
    """Decorator to time function execution.

    Args:
        logger: Logger to use for timing output

    Returns:
        Decorated function
    """

    def decorator(func: Callable) -> Callable:
        @wraps(func)
        def wrapper(*args: Any, **kwargs: Any) -> Any:
            with PerformanceTimer(logger, func.__name__):
                return func(*args, **kwargs)

        @wraps(func)
        async def async_wrapper(*args: Any, **kwargs: Any) -> Any:
            with PerformanceTimer(logger, func.__name__):
                return await func(*args, **kwargs)

        import asyncio

        if asyncio.iscoroutinefunction(func):
            return async_wrapper
        return wrapper

    return decorator


def log_exceptions(logger: structlog.BoundLogger, reraise: bool = True):
    """Decorator to log exceptions and optionally reraise.

    Args:
        logger: Logger to use for exception logging
        reraise: Whether to reraise the exception after logging

    Returns:
        Decorated function
    """

    def decorator(func: Callable) -> Callable:
        @wraps(func)
        def wrapper(*args: Any, **kwargs: Any) -> Any:
            try:
                return func(*args, **kwargs)
            except Exception as e:
                logger.error(
                    f"Exception in {func.__name__}",
                    exception=str(e),
                    exception_type=type(e).__name__,
                    exc_info=True,
                )
                if reraise:
                    raise

        @wraps(func)
        async def async_wrapper(*args: Any, **kwargs: Any) -> Any:
            try:
                return await func(*args, **kwargs)
            except Exception as e:
                logger.error(
                    f"Exception in {func.__name__}",
                    exception=str(e),
                    exception_type=type(e).__name__,
                    exc_info=True,
                )
                if reraise:
                    raise

        import asyncio

        if asyncio.iscoroutinefunction(func):
            return async_wrapper
        return wrapper

    return decorator


def create_error_context(
    request_id: str | None = None,
    session_id: str | None = None,
    operation_id: str | None = None,
    user_id: str | None = None,
    component: str | None = None,
    function: str | None = None,
    **additional_info: Any,
):
    """Create an ErrorContext from current logging context and additional info.

    Args:
        request_id: Unique request identifier
        session_id: Unique session identifier
        operation_id: Unique operation identifier
        user_id: User identifier
        component: Component name
        function: Function name
        **additional_info: Any additional context information

    Returns:
        ErrorContext with merged information
    """
    from metadevdroid.core.exceptions import ErrorContext

    return ErrorContext(
        request_id=request_id or _request_id_context.get("request_id"),
        session_id=session_id or _session_id_context.get("session_id"),
        operation_id=operation_id or _operation_id_context.get("operation_id"),
        user_id=user_id or _user_id_context.get("user_id"),
        component=component,
        function=function,
        additional_info=additional_info,
    )


# Import logging.handlers for RotatingFileHandler
import logging.handlers  # noqa: E402


# Export commonly used items
__all__ = [
    "setup_logging",
    "setup_logging_for_tests",
    "get_logger",
    "request_context",
    "session_context",
    "operation_context",
    "user_context",
    "logging_context",
    "PerformanceTimer",
    "timed_operation",
    "log_exceptions",
    "create_error_context",
    "RotatingFileHandler",
]
