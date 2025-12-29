"""
MetaDevDroid: AI-powered development assistant using FastAPI, LangChain, and LangGraph.

This package provides a comprehensive framework for building AI-powered
development assistance tools with:
- Agent framework with LangChain/LangGraph integration
- Vector-based memory storage with ChromaDB
- Session caching with Redis
- RAG (Retrieval-Augmented Generation) support
- Web UI and CLI interfaces
- RESTful API
"""

__version__ = "0.1.0"
__author__ = "MetaDevDroid Team"

# Core module exports
from .config import (
    get_settings,
    reload_settings,
    create_config_loader,
    Settings,
    ConfigLoader,
    DatabaseSettings,
    APISettings,
    LoggingSettings,
    AgentSettings,
    SecuritySettings,
    MetricsSettings,
)

from .core import (
    # Exceptions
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
    # Logging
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
    # Utilities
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
    # Config
    "get_settings",
    "reload_settings",
    "create_config_loader",
    "Settings",
    "ConfigLoader",
    "DatabaseSettings",
    "APISettings",
    "LoggingSettings",
    "AgentSettings",
    "SecuritySettings",
    "MetricsSettings",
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
