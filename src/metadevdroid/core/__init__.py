"""Core utilities and shared functionality for MetaDevDroid.

This module provides:
- Custom exception hierarchy with error codes and context
- Advanced logging configuration with structured output
- Configuration management with YAML/JSON/env var support
- Utility functions for async operations, retries, and validation
"""

# Exceptions
from .exceptions import (
    ErrorCode,
    ErrorContext,
    ErrorSeverity,
    MetaDevDroidException,
    ValidationError,
    ConfigurationError,
    RuntimeError,
    AgentError,
    MemoryError,
    APIError,
    DatabaseError,
    wrap_exception,
)

# Logging
from .logging import (
    setup_logging,
    setup_logging_for_tests,
    get_logger,
    request_context,
    session_context,
    operation_context,
    user_context,
    logging_context,
    PerformanceTimer,
    timed_operation,
    log_exceptions,
    create_error_context,
    RotatingFileHandler,
)

# Utilities
from .utils import (
    async_timeout,
    measure_time,
    semaphore_limiter,
    retry,
    RateLimiter,
    TokenBucketRateLimiter,
    PerformanceMetrics,
    get_performance_metrics,
    timed,
    clear_performance_metrics,
    validate_model,
    sanitize_input,
    sanitize_dict,
    gather_with_concurrency,
    wait_for_first,
    generate_request_id,
)

__all__ = [
    # Exceptions
    "ErrorCode",
    "ErrorContext",
    "ErrorSeverity",
    "MetaDevDroidException",
    "ValidationError",
    "ConfigurationError",
    "RuntimeError",
    "AgentError",
    "MemoryError",
    "APIError",
    "DatabaseError",
    "wrap_exception",
    # Logging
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
    # Utilities
    "async_timeout",
    "measure_time",
    "semaphore_limiter",
    "retry",
    "RateLimiter",
    "TokenBucketRateLimiter",
    "PerformanceMetrics",
    "get_performance_metrics",
    "timed",
    "clear_performance_metrics",
    "validate_model",
    "sanitize_input",
    "sanitize_dict",
    "gather_with_concurrency",
    "wait_for_first",
    "generate_request_id",
]
