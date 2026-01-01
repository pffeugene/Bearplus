"""Advanced logging configuration using structlog with multiple handlers."""

from __future__ import annotations

import logging
import logging.handlers
import os
import sys
import threading
import time
import uuid
from contextlib import contextmanager
from enum import Enum
from pathlib import Path
from typing import Any

import structlog
from metadevdroid.config import get_settings


class LogLevel(str, Enum):
    """Log levels for the application."""

    DEBUG = "DEBUG"
    INFO = "INFO"
    WARNING = "WARNING"
    ERROR = "ERROR"
    CRITICAL = "CRITICAL"


class LogFormat(str, Enum):
    """Log output formats."""

    JSON = "json"
    CONSOLE = "console"
    PLAIN = "plain"


# Thread-local storage for request ID
_request_id_context = threading.local()


def get_request_id() -> str:
    """Get the current request ID from thread-local storage."""
    return getattr(_request_id_context, "request_id", "")


def set_request_id(request_id: str | None = None) -> str:
    """
    Set the request ID in thread-local storage.

    Args:
        request_id: Optional request ID. If not provided, generates a new UUID.

    Returns:
        The request ID that was set.
    """
    if request_id is None:
        request_id = str(uuid.uuid4())
    _request_id_context.request_id = request_id
    return request_id


def clear_request_id() -> None:
    """Clear the request ID from thread-local storage."""
    if hasattr(_request_id_context, "request_id"):
        del _request_id_context.request_id


@contextmanager
def request_context(request_id: str | None = None, **kwargs: Any) -> Any:
    """
    Context manager for setting request context.

    Args:
        request_id: Optional request ID
        **kwargs: Additional context to bind to the logger

    Yields:
        The request ID that was set
    """
    rid = set_request_id(request_id)
    structlog.contextvars.bind_contextvars(request_id=rid, **kwargs)
    try:
        yield rid
    finally:
        clear_request_id()
        structlog.contextvars.unbind_contextvars("request_id", *kwargs.keys())


class PerformanceLogger:
    """Helper class for measuring and logging performance metrics."""

    def __init__(self, logger: structlog.BoundLogger, operation: str):
        self.logger = logger
        self.operation = operation
        self.start_time = time.monotonic()

    def __enter__(self) -> PerformanceLogger:
        return self

    def __exit__(self, exc_type: Any, exc_val: Any, exc_tb: Any) -> None:
        duration = time.monotonic() - self.start_time
        self.logger.info(
            "operation_completed",
            operation=self.operation,
            duration_seconds=duration,
            success=exc_type is None,
        )


def configure_standard_logging(
    log_level: str,
    log_file: str | None = None,
    log_format: LogFormat = LogFormat.JSON,
) -> None:
    """
    Configure standard Python logging with file handlers and rotation.

    Args:
        log_level: Logging level (DEBUG, INFO, WARNING, ERROR, CRITICAL)
        log_file: Optional path to log file
        log_format: Log output format
    """
    root_logger = logging.getLogger()
    root_logger.setLevel(getattr(logging, log_level.upper()))

    # Clear existing handlers
    root_logger.handlers.clear()

    # Console handler
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(getattr(logging, log_level.upper()))
    console_formatter = logging.Formatter("%(message)s")
    console_handler.setFormatter(console_formatter)
    root_logger.addHandler(console_handler)

    # File handler with rotation if log_file is specified
    if log_file:
        log_path = Path(log_file)
        log_path.parent.mkdir(parents=True, exist_ok=True)

        # Rotating file handler (10MB max, keep 5 backups)
        file_handler = logging.handlers.RotatingFileHandler(
            filename=log_file,
            maxBytes=10 * 1024 * 1024,  # 10MB
            backupCount=5,
            encoding="utf-8",
        )
        file_handler.setLevel(getattr(logging, log_level.upper()))
        file_formatter = logging.Formatter("%(message)s")
        file_handler.setFormatter(file_formatter)
        root_logger.addHandler(file_handler)


def get_structlog_processors(log_format: LogFormat = LogFormat.JSON) -> list[Any]:
    """
    Get structlog processors based on log format.

    Args:
        log_format: Log output format

    Returns:
        List of structlog processors
    """
    base_processors = [
        structlog.contextvars.merge_contextvars,
        structlog.processors.add_log_level,
        structlog.processors.StackInfoRenderer(),
        structlog.processors.UnicodeDecoder(),
    ]

    if log_format == LogFormat.JSON:
        processors = base_processors + [
            structlog.processors.TimeStamper(fmt="iso"),
            structlog.processors.format_exc_info,
            structlog.processors.JSONRenderer(),
        ]
    else:  # CONSOLE or PLAIN
        processors = base_processors + [
            structlog.dev.ConsoleRenderer(colors=log_format == LogFormat.CONSOLE),
        ]

    return processors


def setup_logging(
    log_level: str | None = None,
    log_file: str | None = None,
    log_format: LogFormat = LogFormat.JSON,
    enable_performance_logging: bool = True,
) -> None:
    """
    Configure structured logging for the application.

    Args:
        log_level: Optional logging level (defaults to config)
        log_file: Optional path to log file
        log_format: Log output format (JSON, CONSOLE, PLAIN)
        enable_performance_logging: Whether to enable performance metrics logging
    """
    settings = get_settings()

    # Determine log level
    level = log_level or settings.log_level

    # Configure standard Python logging
    final_log_file = log_file or os.environ.get("METADEV_DROID_LOG_FILE")
    configure_standard_logging(level, final_log_file, log_format)

    # Get processors
    processors = get_structlog_processors(log_format)

    # Add performance logging processor if enabled
    if enable_performance_logging:
        # Performance logging is done via the PerformanceLogger class
        pass

    # Configure structlog
    structlog.configure(
        processors=processors,
        wrapper_class=structlog.make_filtering_bound_logger(
            getattr(logging, level.upper())
        ),
        context_class=dict,
        logger_factory=structlog.WriteLoggerFactory(),
        cache_logger_on_first_use=True,
    )


def setup_logging_for_environment(environment: str) -> None:
    """
    Setup logging optimized for specific environments.

    Args:
        environment: Environment name (local, dev, test, production)
    """
    match environment:
        case "local" | "dev":
            # Development: Console output with colors, detailed logging
            setup_logging(
                log_level="DEBUG",
                log_format=LogFormat.CONSOLE,
                enable_performance_logging=True,
            )
        case "test":
            # Testing: Minimal output, warnings only
            setup_logging(
                log_level="WARNING",
                log_format=LogFormat.PLAIN,
                enable_performance_logging=False,
            )
        case "production":
            # Production: JSON format, file logging
            log_file = os.environ.get("METADEV_DROID_LOG_FILE", "./logs/metadevdroid.log")
            setup_logging(
                log_level="INFO",
                log_file=log_file,
                log_format=LogFormat.JSON,
                enable_performance_logging=True,
            )
        case _:
            # Default to INFO with JSON format
            setup_logging()


def get_logger(name: str | None = None) -> structlog.BoundLogger:
    """
    Get a structured logger instance.

    Args:
        name: Optional logger name

    Returns:
        A bound logger instance
    """
    return structlog.get_logger(name)


def bind_logger_context(**kwargs: Any) -> None:
    """
    Bind context variables to all loggers in the current thread.

    Args:
        **kwargs: Context key-value pairs to bind
    """
    structlog.contextvars.bind_contextvars(**kwargs)


def unbind_logger_context(*keys: str) -> None:
    """
    Unbind context variables from all loggers in the current thread.

    Args:
        *keys: Context keys to unbind
    """
    structlog.contextvars.unbind_contextvars(*keys)


@contextmanager
def logger_context(**kwargs: Any) -> Any:
    """
    Context manager for temporarily binding logger context.

    Args:
        **kwargs: Context key-value pairs to bind

    Yields:
        None
    """
    bind_logger_context(**kwargs)
    try:
        yield
    finally:
        unbind_logger_context(*kwargs.keys())


class RequestLogger:
    """
    Helper class for request-scoped logging.

    Automatically generates and manages request IDs.
    """

    def __init__(
        self,
        logger: structlog.BoundLogger | None = None,
        request_id: str | None = None,
        **context: Any,
    ):
        self.logger = logger or get_logger("request")
        self.request_id = request_id or str(uuid.uuid4())
        self.context = context

    def __enter__(self) -> RequestLogger:
        """Enter the request context."""
        set_request_id(self.request_id)
        bind_logger_context(**self.context)
        return self

    def __exit__(self, exc_type: Any, exc_val: Any, exc_tb: Any) -> None:
        """Exit the request context."""
        if exc_type is not None:
            self.logger.error(
                "request_failed",
                request_id=self.request_id,
                exception_type=exc_type.__name__,
                exception_message=str(exc_val),
            )
        else:
            self.logger.info("request_completed", request_id=self.request_id)

        clear_request_id()
        unbind_logger_context(*self.context.keys())

    def info(self, event: str, **kwargs: Any) -> None:
        """Log an info message with request context."""
        self.logger.info(event, request_id=self.request_id, **kwargs)

    def error(self, event: str, **kwargs: Any) -> None:
        """Log an error message with request context."""
        self.logger.error(event, request_id=self.request_id, **kwargs)

    def debug(self, event: str, **kwargs: Any) -> None:
        """Log a debug message with request context."""
        self.logger.debug(event, request_id=self.request_id, **kwargs)

    def warning(self, event: str, **kwargs: Any) -> None:
        """Log a warning message with request context."""
        self.logger.warning(event, request_id=self.request_id, **kwargs)


def setup_logging_for_tests() -> None:
    """Setup logging for tests (disables colors and timestamps)."""
    structlog.configure(
        processors=[
            structlog.processors.add_log_level,
            structlog.processors.UnicodeDecoder(),
            structlog.dev.ConsoleRenderer(colors=False),
        ],
        wrapper_class=structlog.make_filtering_bound_logger(logging.WARNING),
        context_class=dict,
        logger_factory=structlog.WriteLoggerFactory(),
        cache_logger_on_first_use=True,
    )
