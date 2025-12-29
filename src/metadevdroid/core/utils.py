"""Core utilities for MetaDevDroid.

This module provides:
- Async context managers
- Retry decorators with exponential backoff
- Rate limiting utilities
- Performance monitoring/timing decorators
- Validation helpers
"""

from __future__ import annotations

import asyncio
import functools
import hashlib
import inspect
import json
import logging
import random
import threading
import time
from contextlib import asynccontextmanager
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import (
    Any,
    AsyncGenerator,
    Awaitable,
    Callable,
    Type,
    TypeVar,
)

from pydantic import BaseModel, ValidationError as PydanticValidationError

from metadevdroid.core.exceptions import (
    ErrorContext,
    ErrorSeverity,
    MetaDevDroidException,
    ValidationError,
    wrap_exception,
)


# Type variables
T = TypeVar("T")
R = TypeVar("R")


# Async context managers
@asynccontextmanager
async def async_timeout(
    seconds: float,
    operation_name: str = "operation",
) -> AsyncGenerator[None, None]:
    """Context manager for async operations with timeout.

    Args:
        seconds: Timeout in seconds
        operation_name: Name of the operation for error messages

    Raises:
        TimeoutError: If the operation exceeds the timeout
    """
    try:
        async with asyncio.timeout(seconds):
            yield
    except asyncio.TimeoutError:
        raise TimeoutError(f"{operation_name} timed out after {seconds} seconds")


@asynccontextmanager
async def measure_time() -> AsyncGenerator[dict[str, Any], None]:
    """Context manager to measure execution time.

    Yields:
        Dictionary with timing information
    """
    start_time = time.perf_counter()
    start_memory = _get_memory_usage_mb()
    context: dict[str, Any] = {}

    try:
        yield context
    finally:
        end_time = time.perf_counter()
        end_memory = _get_memory_usage_mb()

        context["duration_ms"] = (end_time - start_time) * 1000
        context["memory_delta_mb"] = end_memory - start_memory
        context["start_time"] = start_time
        context["end_time"] = end_time


def _get_memory_usage_mb() -> float:
    """Get current memory usage in MB."""
    try:
        import psutil

        process = psutil.Process()
        return process.memory_info().rss / (1024 * 1024)
    except ImportError:
        # Fallback if psutil is not available
        return 0.0


@asynccontextmanager
async def semaphore_limiter(
    semaphore: asyncio.Semaphore,
    timeout_seconds: float = 30.0,
) -> AsyncGenerator[None, None]:
    """Context manager to limit concurrent operations using a semaphore.

    Args:
        semaphore: The semaphore to use for limiting
        timeout_seconds: How long to wait for the semaphore

    Raises:
        TimeoutError: If the semaphore cannot be acquired within timeout
    """
    try:
        async with asyncio.timeout(timeout_seconds):
            async with semaphore:
                yield
    except asyncio.TimeoutError:
        raise TimeoutError(
            f"Could not acquire semaphore within {timeout_seconds} seconds"
        )


# Retry decorator with exponential backoff
def retry(
    max_attempts: int = 3,
    base_delay: float = 1.0,
    max_delay: float = 60.0,
    exponential_base: float = 2.0,
    jitter: float = 0.1,
    exceptions: tuple[Type[Exception], ...] = (Exception,),
    on_retry: Callable[[Exception, int], None] | None = None,
) -> Callable:
    """Decorator to retry a function with exponential backoff.

    Args:
        max_attempts: Maximum number of retry attempts
        base_delay: Initial delay between retries (seconds)
        max_delay: Maximum delay between retries (seconds)
        exponential_base: Base for exponential backoff calculation
        jitter: Random jitter factor (0-1)
        exceptions: Tuple of exception types to catch and retry
        on_retry: Optional callback called on each retry with (exception, attempt)

    Returns:
        Decorated function

    Example:
        @retry(max_attempts=5, base_delay=0.5)
        async def fetch_data(url: str) -> dict:
            ...
    """

    def decorator(func: Callable[..., Awaitable[R]]) -> Callable[..., Awaitable[R]]:
        @functools.wraps(func)
        async def async_wrapper(*args: Any, **kwargs: Any) -> R:
            last_exception: Exception | None = None

            for attempt in range(1, max_attempts + 1):
                try:
                    return await func(*args, **kwargs)
                except exceptions as e:
                    last_exception = e

                    if attempt < max_attempts:
                        # Calculate delay with exponential backoff and jitter
                        delay = min(base_delay * (exponential_base ** (attempt - 1)), max_delay)
                        delay_with_jitter = delay * (1 + random.uniform(-jitter, jitter))

                        if on_retry:
                            on_retry(e, attempt)

                        await asyncio.sleep(delay_with_jitter)

            # All retries exhausted
            if last_exception:
                raise last_exception
            raise Exception("Retry attempts exhausted")

        @functools.wraps(func)
        def sync_wrapper(*args: Any, **kwargs: Any) -> R:
            last_exception: Exception | None = None

            for attempt in range(1, max_attempts + 1):
                try:
                    return func(*args, **kwargs)
                except exceptions as e:
                    last_exception = e

                    if attempt < max_attempts:
                        delay = min(base_delay * (exponential_base ** (attempt - 1)), max_delay)
                        delay_with_jitter = delay * (1 + random.uniform(-jitter, jitter))

                        if on_retry:
                            on_retry(e, attempt)

                        time.sleep(delay_with_jitter)

            if last_exception:
                raise last_exception
            raise Exception("Retry attempts exhausted")

        if inspect.iscoroutinefunction(func):
            return async_wrapper
        return sync_wrapper

    return decorator


# Rate limiting utilities
class RateLimiter:
    """Rate limiter using sliding window algorithm.

    Attributes:
        rate: Number of operations allowed per window
        window_seconds: Time window in seconds
    """

    def __init__(
        self,
        rate: int,
        window_seconds: int = 60,
    ) -> None:
        """Initialize rate limiter.

        Args:
            rate: Number of operations allowed per window
            window_seconds: Time window in seconds
        """
        self.rate = rate
        self.window_seconds = window_seconds
        self._timestamps: list[float] = []
        self._lock = asyncio.Lock()

    async def acquire(self) -> float:
        """Acquire a rate limit slot.

        Returns:
            Wait time in seconds before the next operation can proceed

        Raises:
            asyncio.QueueFull: If rate limit is exceeded
        """
        async with self._lock:
            now = time.monotonic()
            window_start = now - self.window_seconds

            # Remove old timestamps outside the window
            self._timestamps = [ts for ts in self._timestamps if ts > window_start]

            if len(self._timestamps) >= self.rate:
                # Rate limit exceeded, calculate wait time
                oldest_in_window = min(self._timestamps)
                wait_time = oldest_in_window + self.window_seconds - now
                return max(0, wait_time)

            # Add current timestamp
            self._timestamps.append(now)
            return 0.0

    async def __aenter__(self) -> None:
        wait_time = await self.acquire()
        if wait_time > 0:
            await asyncio.sleep(wait_time)

    async def __aexit__(self, *args: Any) -> None:
        pass


class TokenBucketRateLimiter:
    """Token bucket rate limiter.

    This implementation allows for burst traffic while maintaining
    a sustained rate limit.
    """

    def __init__(
        self,
        rate: int,
        capacity: int | None = None,
        refill_time_seconds: float = 1.0,
    ) -> None:
        """Initialize token bucket rate limiter.

        Args:
            rate: Tokens added per refill_time_seconds
            capacity: Maximum tokens the bucket can hold (defaults to rate)
            refill_time_seconds: Time between token refills
        """
        self.rate = rate
        self.capacity = capacity or rate
        self.refill_time = refill_time_seconds
        self._tokens: float = self.capacity
        self._last_refill: float = time.monotonic()
        self._lock = asyncio.Lock()

    async def consume(self, tokens: int = 1) -> bool:
        """Try to consume tokens from the bucket.

        Args:
            tokens: Number of tokens to consume

        Returns:
            True if tokens were consumed, False if bucket is empty
        """
        async with self._lock:
            now = time.monotonic()
            time_since_refill = now - self._last_refill

            # Refill tokens based on elapsed time
            refills = int(time_since_refill / self.refill_time)
            if refills > 0:
                self._tokens = min(
                    self.capacity,
                    self._tokens + refills * self.rate,
                )
                self._last_refill = now

            if self._tokens >= tokens:
                self._tokens -= tokens
                return True

            return False

    async def get_wait_time(self, tokens: int = 1) -> float:
        """Get the wait time needed for tokens to be available.

        Args:
            tokens: Number of tokens needed

        Returns:
            Wait time in seconds
        """
        async with self._lock:
            now = time.monotonic()
            time_since_refill = now - self._last_refill

            # Calculate tokens if we refill now
            refills = int(time_since_refill / self.refill_time)
            current_tokens = min(
                self.capacity,
                self._tokens + refills * self.rate,
            )

            if current_tokens >= tokens:
                return 0.0

            # Calculate how long until enough tokens are available
            tokens_needed = tokens - current_tokens
            return tokens_needed * self.refill_time / self.rate


# Performance monitoring
@dataclass
class PerformanceMetrics:
    """Performance metrics for a function or operation."""

    function_name: str
    call_count: int = 0
    total_time_ms: float = 0.0
    min_time_ms: float = float("inf")
    max_time_ms: float = 0.0
    avg_time_ms: float = 0.0
    last_call_time: datetime | None = None

    def record(self, duration_ms: float) -> None:
        """Record a new measurement."""
        self.call_count += 1
        self.total_time_ms += duration_ms
        self.min_time_ms = min(self.min_time_ms, duration_ms)
        self.max_time_ms = max(self.max_time_ms, duration_ms)
        self.avg_time_ms = self.total_time_ms / self.call_count
        self.last_call_time = datetime.utcnow()


# Global metrics storage
_performance_metrics: dict[str, PerformanceMetrics] = {}
_metrics_lock = threading.Lock()


def get_performance_metrics(function_name: str | None = None) -> dict[str, PerformanceMetrics] | PerformanceMetrics:
    """Get performance metrics for functions.

    Args:
        function_name: Optional function name to get metrics for

    Returns:
        Metrics dictionary or specific function metrics
    """
    if function_name:
        return _performance_metrics.get(function_name)
    return _performance_metrics.copy()


def timed(name: str | None = None) -> Callable:
    """Decorator to time function execution and record metrics.

    Args:
        name: Optional custom name for metrics (defaults to function name)

    Returns:
        Decorated function
    """

    def decorator(func: Callable) -> Callable:
        @functools.wraps(func)
        async def async_wrapper(*args: Any, **kwargs: Any) -> Any:
            start_time = time.perf_counter()

            try:
                return await func(*args, **kwargs)
            finally:
                duration_ms = (time.perf_counter() - start_time) * 1000
                metric_name = name or func.__name__

                with _metrics_lock:
                    if metric_name not in _performance_metrics:
                        _performance_metrics[metric_name] = PerformanceMetrics(
                            function_name=metric_name
                        )
                    _performance_metrics[metric_name].record(duration_ms)

        @functools.wraps(func)
        def sync_wrapper(*args: Any, **kwargs: Any) -> Any:
            start_time = time.perf_counter()

            try:
                return func(*args, **kwargs)
            finally:
                duration_ms = (time.perf_counter() - start_time) * 1000
                metric_name = name or func.__name__

                with _metrics_lock:
                    if metric_name not in _performance_metrics:
                        _performance_metrics[metric_name] = PerformanceMetrics(
                            function_name=metric_name
                        )
                    _performance_metrics[metric_name].record(duration_ms)

        if asyncio.iscoroutinefunction(func):
            return async_wrapper
        return sync_wrapper

    return decorator


def clear_performance_metrics() -> None:
    """Clear all performance metrics."""
    global _performance_metrics
    _performance_metrics = {}


# Validation helpers
def validate_model(
    model_class: Type[BaseModel],
    data: dict[str, Any] | None = None,
    raise_errors: bool = True,
) -> tuple[bool, dict[str, Any] | None, list[str] | None]:
    """Validate data against a Pydantic model.

    Args:
        model_class: Pydantic model class to validate against
        data: Data to validate
        raise_errors: Whether to raise ValidationError on failure

    Returns:
        Tuple of (is_valid, validated_data, errors)
    """
    if data is None:
        data = {}

    try:
        validated = model_class.model_validate(data)
        return True, validated.model_dump(), None
    except PydanticValidationError as e:
        errors = []
        for error in e.errors():
            errors.append(f"{'.'.join(str(loc) for loc in error['loc'])}: {error['msg']}")

        if raise_errors:
            raise ValidationError(
                "Validation failed",
                details={"errors": errors},
                context=ErrorContext(function="validate_model"),
            )

        return False, None, errors


def sanitize_input(
    value: Any,
    max_length: int | None = None,
    strip_whitespace: bool = True,
) -> str:
    """Sanitize a string input value.

    Args:
        value: Value to sanitize
        max_length: Maximum allowed length
        strip_whitespace: Whether to strip whitespace

    Returns:
        Sanitized string
    """
    if value is None:
        return ""

    s = str(value)

    if strip_whitespace:
        s = s.strip()

    if max_length and len(s) > max_length:
        s = s[:max_length]

    return s


def sanitize_dict(
    data: dict[str, Any],
    max_string_length: int = 10000,
    max_depth: int = 5,
    forbidden_keys: set[str] | None = None,
) -> dict[str, Any]:
    """Recursively sanitize a dictionary.

    Removes or truncates sensitive or oversized values.

    Args:
        data: Dictionary to sanitize
        max_string_length: Maximum length for string values
        max_depth: Maximum recursion depth
        forbidden_keys: Keys to remove completely

    Returns:
        Sanitized dictionary
    """
    if max_depth <= 0:
        return {}

    forbidden_keys = forbidden_keys or set()
    result: dict[str, Any] = {}

    for key, value in data.items():
        # Remove forbidden keys
        if key.lower() in {k.lower() for k in forbidden_keys}:
            continue

        # Handle nested dictionaries
        if isinstance(value, dict):
            result[key] = sanitize_dict(
                value,
                max_string_length,
                max_depth - 1,
                forbidden_keys,
            )
        # Handle lists
        elif isinstance(value, list):
            sanitized_list = []
            for item in value:
                if isinstance(item, dict):
                    sanitized_list.append(
                        sanitize_dict(item, max_string_length, max_depth - 1, forbidden_keys)
                    )
                elif isinstance(item, str):
                    sanitized_list.append(item[:max_string_length])
                else:
                    sanitized_list.append(item)
            result[key] = sanitized_list
        # Handle strings
        elif isinstance(value, str):
            result[key] = value[:max_string_length]
        # Other values (keep as-is)
        else:
            result[key] = value

    return result


# Async utilities
async def gather_with_concurrency(
    max_concurrency: int,
    *tasks: Awaitable[T],
) -> list[T]:
    """Run tasks with limited concurrency.

    Args:
        max_concurrency: Maximum number of concurrent tasks
        tasks: Awaitables to run

    Returns:
        List of results in the same order as the tasks
    """
    semaphore = asyncio.Semaphore(max_concurrency)

    async def run_with_semaphore(task: Awaitable[T]) -> T:
        async with semaphore:
            return await task

    return await asyncio.gather(*(run_with_semaphore(task) for task in tasks))


async def wait_for_first(
    *tasks: Awaitable[T],
    timeout: float | None = None,
) -> T:
    """Wait for the first task to complete.

    Args:
        tasks: Awaitables to run
        timeout: Optional timeout

    Returns:
        Result of the first completed task

    Raises:
        TimeoutError: If timeout is reached before any task completes
        Exception: If all tasks fail
    """
    done: set[asyncio.Task] = set()
    pending: set[asyncio.Task] = set()

    for task in tasks:
        if isinstance(task, asyncio.Task):
            done.add(task)
        else:
            pending.add(asyncio.create_task(task))

    all_tasks = done | pending

    try:
        done, pending = await asyncio.wait(
            all_tasks,
            timeout=timeout,
            return_when=asyncio.FIRST_COMPLETED,
        )
    finally:
        # Cancel pending tasks
        for task in pending:
            task.cancel()

    # Check for exceptions
    for task in done:
        if task.exception() is not None:
            continue  # Skip tasks with exceptions

        return task.result()

    # All completed tasks have exceptions
    if done:
        first_exc = next(iter(done)).exception()
        if isinstance(first_exc, Exception):
            raise first_exc

    raise RuntimeError("No tasks completed")


def generate_request_id() -> str:
    """Generate a unique request ID.

    Returns:
        Unique request ID string
    """
    timestamp = datetime.utcnow().isoformat()
    random_part = random.randint(0, 999999)
    return hashlib.sha256(f"{timestamp}{random_part}".encode()).hexdigest()[:16]


# Export commonly used items
__all__ = [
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
