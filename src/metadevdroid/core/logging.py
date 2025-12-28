"""Advanced structured logging configuration using structlog.

This module provides production-ready logging with:
- Environment-specific log levels and formats
- Multiple output handlers (console, file, JSON)
- Request ID tracking for distributed tracing
- Performance metrics logging
- Contextual logging with user, session, and operation IDs
- Log rotation and archiving
- Custom formatters for different environments
"""

import logging
import logging.handlers
import os
import sys
from contextvars import ContextVar
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, Optional

import structlog
from structlog.types import EventDict, Processor

LOG_DIR = Path("logs")
REQUEST_ID_VAR: ContextVar[Optional[str]] = ContextVar("request_id", default=None)
SESSION_ID_VAR: ContextVar[Optional[str]] = ContextVar("session_id", default=None)
USER_ID_VAR: ContextVar[Optional[str]] = ContextVar("user_id", default=None)
OPERATION_ID_VAR: ContextVar[Optional[str]] = ContextVar("operation_id", default=None)


def add_context_vars(logger: Any, method_name: str, event_dict: EventDict) -> EventDict:
    """Add context variables to log events."""
    if request_id := REQUEST_ID_VAR.get():
        event_dict["request_id"] = request_id
    if session_id := SESSION_ID_VAR.get():
        event_dict["session_id"] = session_id
    if user_id := USER_ID_VAR.get():
        event_dict["user_id"] = user_id
    if operation_id := OPERATION_ID_VAR.get():
        event_dict["operation_id"] = operation_id
    return event_dict


def add_app_context(logger: Any, method_name: str, event_dict: EventDict) -> EventDict:
    """Add application-level context to log events."""
    event_dict["app"] = "metadevdroid"
    event_dict["pid"] = os.getpid()
    return event_dict


def setup_file_handler(
    log_level: int,
    log_file: str = "metadevdroid.log",
    max_bytes: int = 10 * 1024 * 1024,
    backup_count: int = 5,
) -> logging.handlers.RotatingFileHandler:
    """Setup rotating file handler for logs.

    Args:
        log_level: Logging level
        log_file: Log file name
        max_bytes: Maximum bytes per file
        backup_count: Number of backup files to keep

    Returns:
        Configured rotating file handler
    """
    LOG_DIR.mkdir(exist_ok=True)
    handler = logging.handlers.RotatingFileHandler(
        LOG_DIR / log_file,
        maxBytes=max_bytes,
        backupCount=backup_count,
    )
    handler.setLevel(log_level)
    handler.setFormatter(logging.Formatter("%(message)s"))
    return handler


def setup_json_handler(
    log_level: int,
    log_file: str = "metadevdroid.json",
    max_bytes: int = 10 * 1024 * 1024,
    backup_count: int = 5,
) -> logging.handlers.RotatingFileHandler:
    """Setup rotating JSON file handler for structured logs.

    Args:
        log_level: Logging level
        log_file: Log file name
        max_bytes: Maximum bytes per file
        backup_count: Number of backup files to keep

    Returns:
        Configured rotating file handler
    """
    LOG_DIR.mkdir(exist_ok=True)
    handler = logging.handlers.RotatingFileHandler(
        LOG_DIR / log_file,
        maxBytes=max_bytes,
        backupCount=backup_count,
    )
    handler.setLevel(log_level)
    handler.setFormatter(logging.Formatter("%(message)s"))
    return handler


def get_log_level_from_env() -> int:
    """Get log level from environment variable."""
    level_name = os.getenv("LOG_LEVEL", "INFO").upper()
    return getattr(logging, level_name, logging.INFO)


def get_environment() -> str:
    """Get current environment."""
    return os.getenv("ENVIRONMENT", "local").lower()


def setup_logging(
    log_level: Optional[str] = None,
    enable_file_logging: bool = True,
    enable_json_logging: bool = False,
) -> None:
    """Configure structured logging with environment-specific settings.

    Args:
        log_level: Override log level (DEBUG, INFO, WARNING, ERROR)
        enable_file_logging: Enable file-based logging
        enable_json_logging: Enable separate JSON log file
    """
    if log_level:
        level = getattr(logging, log_level.upper(), logging.INFO)
    else:
        level = get_log_level_from_env()

    environment = get_environment()

    logging.basicConfig(
        format="%(message)s",
        stream=sys.stdout,
        level=level,
    )

    root_logger = logging.getLogger()
    root_logger.setLevel(level)

    if enable_file_logging:
        file_handler = setup_file_handler(level)
        root_logger.addHandler(file_handler)

    if enable_json_logging:
        json_handler = setup_json_handler(level)
        root_logger.addHandler(json_handler)

    processors: list[Processor] = [
        structlog.contextvars.merge_contextvars,
        add_context_vars,
        add_app_context,
        structlog.stdlib.add_logger_name,
        structlog.stdlib.add_log_level,
        structlog.stdlib.PositionalArgumentsFormatter(),
        structlog.processors.TimeStamper(fmt="iso"),
        structlog.processors.StackInfoRenderer(),
    ]

    if environment == "production":
        processors.extend(
            [
                structlog.processors.format_exc_info,
                structlog.processors.UnicodeDecoder(),
                structlog.processors.JSONRenderer(),
            ]
        )
    elif environment == "test":
        processors.extend(
            [
                structlog.processors.format_exc_info,
                structlog.dev.ConsoleRenderer(colors=False),
            ]
        )
    else:
        processors.extend(
            [
                structlog.processors.format_exc_info,
                structlog.processors.UnicodeDecoder(),
                structlog.dev.ConsoleRenderer(colors=True),
            ]
        )

    structlog.configure(
        processors=processors,
        wrapper_class=structlog.make_filtering_bound_logger(level),
        context_class=dict,
        logger_factory=structlog.stdlib.LoggerFactory(),
        cache_logger_on_first_use=True,
    )


def get_logger(name: Optional[str] = None) -> structlog.stdlib.BoundLogger:
    """Get a structured logger instance.

    Args:
        name: Logger name (usually __name__)

    Returns:
        Configured bound logger
    """
    return structlog.get_logger(name)


def set_request_id(request_id: str) -> None:
    """Set request ID in context for distributed tracing."""
    REQUEST_ID_VAR.set(request_id)


def set_session_id(session_id: str) -> None:
    """Set session ID in context."""
    SESSION_ID_VAR.set(session_id)


def set_user_id(user_id: str) -> None:
    """Set user ID in context."""
    USER_ID_VAR.set(user_id)


def set_operation_id(operation_id: str) -> None:
    """Set operation ID in context."""
    OPERATION_ID_VAR.set(operation_id)


def clear_context() -> None:
    """Clear all context variables."""
    REQUEST_ID_VAR.set(None)
    SESSION_ID_VAR.set(None)
    USER_ID_VAR.set(None)
    OPERATION_ID_VAR.set(None)


def log_performance_metric(
    operation: str,
    duration: float,
    metadata: Optional[Dict[str, Any]] = None,
) -> None:
    """Log a performance metric.

    Args:
        operation: Name of the operation
        duration: Duration in seconds
        metadata: Additional metadata
    """
    logger = get_logger("metrics")
    log_data = {
        "operation": operation,
        "duration_seconds": duration,
        "duration_ms": duration * 1000,
    }
    if metadata:
        log_data.update(metadata)

    logger.info("performance_metric", **log_data)


def setup_logging_for_tests() -> None:
    """Setup logging optimized for test runs."""
    logging.basicConfig(
        format="%(message)s",
        stream=sys.stdout,
        level=logging.WARNING,
    )

    structlog.configure(
        processors=[
            structlog.stdlib.add_logger_name,
            structlog.stdlib.add_log_level,
            structlog.processors.TimeStamper(fmt="iso"),
            structlog.processors.StackInfoRenderer(),
            structlog.processors.format_exc_info,
            structlog.dev.ConsoleRenderer(colors=False),
        ],
        wrapper_class=structlog.make_filtering_bound_logger(logging.WARNING),
        context_class=dict,
        logger_factory=structlog.stdlib.LoggerFactory(),
        cache_logger_on_first_use=True,
    )
