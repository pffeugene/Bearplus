from __future__ import annotations

from functools import wraps
from typing import Any, Callable, Dict, TypeVar

import structlog
from structlog.stdlib import BoundLogger


class CoreRuntimeError(Exception):
    """Base error for runtime related failures."""


class ConfigurationError(CoreRuntimeError):
    """Raised when dependencies are misconfigured."""


class MemoryOperationError(CoreRuntimeError):
    """Raised when shared memory operations fail."""


class AgentExecutionError(CoreRuntimeError):
    """Raised when an agent fails to complete its work."""


class PipelineExecutionError(CoreRuntimeError):
    """Raised for unexpected pipeline level failures."""


F = TypeVar("F", bound=Callable[..., Any])


def error_envelope(operation: str, exc: Exception) -> Dict[str, Any]:
    return {
        "operation": operation,
        "error_type": exc.__class__.__name__,
        "message": str(exc),
    }


def structured_errors(operation: str) -> Callable[[F], F]:
    """Decorator that logs failures with structured metadata and rethrows."""

    def decorator(func: F) -> F:
        @wraps(func)
        def wrapper(*args: Any, **kwargs: Any):  # type: ignore[misc]
            logger = _resolve_logger(args)
            bound_logger = logger.bind(operation=operation)
            try:
                result = func(*args, **kwargs)
                bound_logger.info("operation_success")
                return result
            except CoreRuntimeError as exc:
                bound_logger.error("operation_failed", **error_envelope(operation, exc))
                raise
            except Exception as exc:  # pragma: no cover - defensive
                bound_logger.exception("operation_failed", **error_envelope(operation, exc))
                raise PipelineExecutionError(str(exc)) from exc

        return wrapper  # type: ignore[misc]

    return decorator


def _resolve_logger(args: Any) -> BoundLogger:
    if args:
        candidate = getattr(args[0], "logger", None)
        if candidate is not None:
            return candidate
    return structlog.get_logger("metadevdroid.core")
