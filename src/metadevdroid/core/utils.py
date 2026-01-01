"""Core utility functions and decorators."""

from __future__ import annotations

import asyncio
import functools
import inspect
import time
import uuid
from collections import defaultdict
from contextlib import asynccontextmanager, contextmanager
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from functools import wraps
from typing import (
    Any,
    AsyncGenerator,
    Callable,
    Coroutine,
    Generic,
    TypeVar,
    cast,
)

T = TypeVar("T")
R = TypeVar("R")


@dataclass
class RetryStats:
    """Statistics for retry operations."""

    total_attempts: int = 0
    successful_attempts: int = 0
    failed_attempts: int = 0
    total_delay: float = 0.0
    last_attempt_time: float = 0.0


@dataclass
class TimingStats:
    """Statistics for timing operations."""

    start_time: float = field(default_factory=time.monotonic)
    end_time: float = 0.0
    duration: float = 0.0

    def finish(self) -> None:
        """Mark the end time and calculate duration."""
        self.end_time = time.monotonic()
        self.duration = self.end_time - self.start_time


class AsyncRateLimiter:
    """
    Async rate limiter using token bucket algorithm.

    Args:
        rate_limit: Maximum number of operations per time window
        time_window: Time window in seconds
    """

    def __init__(self, rate_limit: int, time_window: float = 1.0) -> None:
        self.rate_limit = rate_limit
        self.time_window = time_window
        self.tokens = rate_limit
        self.last_update = time.monotonic()
        self._lock = asyncio.Lock()

    async def acquire(self) -> None:
        """Acquire a token from the bucket."""
        async with self._lock:
            now = time.monotonic()
            elapsed = now - self.last_update

            # Replenish tokens based on elapsed time
            replenished = elapsed * (self.rate_limit / self.time_window)
            self.tokens = min(self.rate_limit, self.tokens + replenished)
            self.last_update = now

            # Wait if no tokens available
            if self.tokens < 1:
                wait_time = (1 - self.tokens) * (self.time_window / self.rate_limit)
                await asyncio.sleep(wait_time)
                self.tokens = 0
            else:
                self.tokens -= 1


class TokenBucket:
    """
    Token bucket for rate limiting.

    Args:
        capacity: Maximum number of tokens
        refill_rate: Tokens per second to add
    """

    def __init__(self, capacity: int, refill_rate: float) -> None:
        self.capacity = capacity
        self.refill_rate = refill_rate
        self.tokens = capacity
        self.last_refill = time.monotonic()

    async def acquire(self, tokens: int = 1) -> bool:
        """
        Acquire tokens from the bucket.

        Args:
            tokens: Number of tokens to acquire

        Returns:
            True if tokens were acquired, False otherwise
        """
        now = time.monotonic()
        elapsed = now - self.last_refill

        # Refill tokens
        self.tokens = min(self.capacity, self.tokens + elapsed * self.refill_rate)
        self.last_refill = now

        if self.tokens >= tokens:
            self.tokens -= tokens
            return True

        return False


class CircuitBreaker(Generic[R]):
    """
    Circuit breaker pattern implementation.

    Prevents cascading failures by blocking operations when failure threshold is reached.

    Args:
        failure_threshold: Number of failures before opening the circuit
        timeout: Time in seconds before attempting to close the circuit
        recovery_timeout: Time in seconds to wait before moving to half-open state
    """

    CLOSED = "closed"
    OPEN = "open"
    HALF_OPEN = "half_open"

    def __init__(
        self,
        failure_threshold: int = 5,
        timeout: float = 60.0,
        recovery_timeout: float = 10.0,
    ) -> None:
        self.failure_threshold = failure_threshold
        self.timeout = timeout
        self.recovery_timeout = recovery_timeout
        self._state = self.CLOSED
        self._failures = 0
        self._last_failure_time = 0.0
        self._lock = asyncio.Lock()

    async def call(self, func: Callable[..., Coroutine[Any, Any, R]], *args: Any, **kwargs: Any) -> R:
        """
        Execute function with circuit breaker protection.

        Args:
            func: Async function to execute
            *args: Function arguments
            **kwargs: Function keyword arguments

        Returns:
            Function result

        Raises:
            RuntimeError: If circuit is open
        """
        async with self._lock:
            if self._state == self.OPEN:
                if time.monotonic() - self._last_failure_time >= self.timeout:
                    self._state = self.HALF_OPEN
                else:
                    raise RuntimeError("Circuit breaker is open")

        try:
            result = await func(*args, **kwargs)

            async with self._lock:
                if self._state == self.HALF_OPEN:
                    self._state = self.CLOSED
                    self._failures = 0

            return result

        except Exception as e:
            async with self._lock:
                self._failures += 1
                self._last_failure_time = time.monotonic()

                if self._failures >= self.failure_threshold:
                    self._state = self.OPEN

            raise e


def retry(
    max_attempts: int = 3,
    initial_delay: float = 1.0,
    max_delay: float = 60.0,
    exponential_base: float = 2.0,
    jitter: bool = True,
    on_retry: Callable[[Exception, int, float], Any] | None = None,
) -> Callable:
    """
    Retry decorator with exponential backoff.

    Args:
        max_attempts: Maximum number of retry attempts
        initial_delay: Initial delay between retries in seconds
        max_delay: Maximum delay between retries in seconds
        exponential_base: Base for exponential backoff
        jitter: Whether to add random jitter to delay
        on_retry: Optional callback function called on each retry

    Returns:
        Decorated function
    """

    def decorator(func: Callable[..., T]) -> Callable[..., T]:
        @functools.wraps(func)
        def wrapper(*args: Any, **kwargs: Any) -> T:
            stats = RetryStats()
            last_exception: Exception | None = None

            for attempt in range(max_attempts):
                stats.total_attempts += 1
                stats.last_attempt_time = time.monotonic()

                try:
                    result = func(*args, **kwargs)
                    stats.successful_attempts += 1
                    return result

                except Exception as e:
                    stats.failed_attempts += 1
                    last_exception = e

                    if attempt == max_attempts - 1:
                        # Last attempt, raise the exception
                        break

                    # Calculate delay with exponential backoff
                    delay = min(initial_delay * (exponential_base**attempt), max_delay)

                    # Add jitter if enabled
                    if jitter:
                        import random

                        delay = delay * (0.5 + random.random() * 0.5)

                    stats.total_delay += delay

                    # Call on_retry callback if provided
                    if on_retry:
                        on_retry(e, attempt + 1, delay)

                    # Wait before retry
                    time.sleep(delay)

            # All attempts failed, raise the last exception
            if last_exception:
                raise last_exception

            # Shouldn't reach here, but just in case
            raise RuntimeError("All retry attempts failed")

        @functools.wraps(func)
        async def async_wrapper(*args: Any, **kwargs: Any) -> T:
            stats = RetryStats()
            last_exception: Exception | None = None

            for attempt in range(max_attempts):
                stats.total_attempts += 1
                stats.last_attempt_time = time.monotonic()

                try:
                    if inspect.iscoroutinefunction(func):
                        result = await func(*args, **kwargs)
                    else:
                        # Sync function called from async context
                        result = await asyncio.to_thread(func, *args, **kwargs)

                    stats.successful_attempts += 1
                    return result

                except Exception as e:
                    stats.failed_attempts += 1
                    last_exception = e

                    if attempt == max_attempts - 1:
                        break

                    # Calculate delay with exponential backoff
                    delay = min(initial_delay * (exponential_base**attempt), max_delay)

                    # Add jitter if enabled
                    if jitter:
                        import random

                        delay = delay * (0.5 + random.random() * 0.5)

                    stats.total_delay += delay

                    # Call on_retry callback if provided
                    if on_retry:
                        on_retry(e, attempt + 1, delay)

                    # Wait before retry
                    await asyncio.sleep(delay)

            if last_exception:
                raise last_exception

            raise RuntimeError("All retry attempts failed")

        # Return appropriate wrapper based on function type
        if inspect.iscoroutinefunction(func):
            return cast(Callable[..., T], async_wrapper)
        else:
            return wrapper

    return decorator


def async_retry(
    max_attempts: int = 3,
    initial_delay: float = 1.0,
    max_delay: float = 60.0,
    exponential_base: float = 2.0,
    jitter: bool = True,
    on_retry: Callable[[Exception, int, float], Any] | None = None,
) -> Callable:
    """
    Async retry decorator with exponential backoff.

    Args:
        max_attempts: Maximum number of retry attempts
        initial_delay: Initial delay between retries in seconds
        max_delay: Maximum delay between retries in seconds
        exponential_base: Base for exponential backoff
        jitter: Whether to add random jitter to delay
        on_retry: Optional callback function called on each retry

    Returns:
        Decorated async function
    """

    def decorator(func: Callable[..., Coroutine[Any, Any, T]]) -> Callable[..., Coroutine[Any, Any, T]]:
        @functools.wraps(func)
        async def wrapper(*args: Any, **kwargs: Any) -> T:
            stats = RetryStats()
            last_exception: Exception | None = None

            for attempt in range(max_attempts):
                stats.total_attempts += 1
                stats.last_attempt_time = time.monotonic()

                try:
                    result = await func(*args, **kwargs)
                    stats.successful_attempts += 1
                    return result

                except Exception as e:
                    stats.failed_attempts += 1
                    last_exception = e

                    if attempt == max_attempts - 1:
                        break

                    # Calculate delay with exponential backoff
                    delay = min(initial_delay * (exponential_base**attempt), max_delay)

                    # Add jitter if enabled
                    if jitter:
                        import random

                        delay = delay * (0.5 + random.random() * 0.5)

                    stats.total_delay += delay

                    # Call on_retry callback if provided
                    if on_retry:
                        on_retry(e, attempt + 1, delay)

                    # Wait before retry
                    await asyncio.sleep(delay)

            if last_exception:
                raise last_exception

            raise RuntimeError("All retry attempts failed")

        return wrapper

    return decorator


def timing(
    log_results: bool = False,
    logger: Any | None = None,
    operation_name: str | None = None,
) -> Callable:
    """
    Decorator to measure function execution time.

    Args:
        log_results: Whether to log timing results
        logger: Optional logger instance
        operation_name: Optional operation name for logging

    Returns:
        Decorated function
    """

    def decorator(func: Callable[..., T]) -> Callable[..., T]:
        @functools.wraps(func)
        def sync_wrapper(*args: Any, **kwargs: Any) -> T:
            stats = TimingStats()
            try:
                result = func(*args, **kwargs)
                return result
            finally:
                stats.finish()
                if log_results:
                    op_name = operation_name or func.__name__
                    message = f"{op_name} completed in {stats.duration:.4f}s"
                    if logger:
                        logger.info(message)
                    else:
                        print(message)

        @functools.wraps(func)
        async def async_wrapper(*args: Any, **kwargs: Any) -> T:
            stats = TimingStats()
            try:
                result = await func(*args, **kwargs)
                return result
            finally:
                stats.finish()
                if log_results:
                    op_name = operation_name or func.__name__
                    message = f"{op_name} completed in {stats.duration:.4f}s"
                    if logger:
                        logger.info(message)
                    else:
                        print(message)

        if inspect.iscoroutinefunction(func):
            return cast(Callable[..., T], async_wrapper)
        else:
            return sync_wrapper

    return decorator


def validate_required_fields(data: dict[str, Any], required_fields: list[str]) -> None:
    """
    Validate that required fields are present and not None.

    Args:
        data: Dictionary to validate
        required_fields: List of required field names

    Raises:
        ValueError: If any required field is missing or None
    """
    missing_fields = [field for field in required_fields if field not in data or data[field] is None]

    if missing_fields:
        raise ValueError(f"Missing required fields: {', '.join(missing_fields)}")


def validate_type(
    value: Any,
    expected_type: type[T] | tuple[type[T], ...],
    field_name: str = "value",
) -> T:
    """
    Validate that a value is of the expected type.

    Args:
        value: Value to validate
        expected_type: Expected type(s)
        field_name: Name of the field for error messages

    Returns:
        The validated value

    Raises:
        TypeError: If value is not of expected type
    """
    if not isinstance(value, expected_type):
        expected_name = (
            expected_type.__name__
            if isinstance(expected_type, type)
            else " or ".join(t.__name__ for t in expected_type)
        )
        actual_name = type(value).__name__
        raise TypeError(
            f"Expected {field_name} to be {expected_name}, got {actual_name}"
        )
    return cast(T, value)


def generate_id(prefix: str = "") -> str:
    """
    Generate a unique identifier.

    Args:
        prefix: Optional prefix for the ID

    Returns:
        Unique identifier string
    """
    unique_part = str(uuid.uuid4())[:8]
    if prefix:
        return f"{prefix}_{unique_part}"
    return unique_part


def sanitize_string(value: str, max_length: int = 255) -> str:
    """
    Sanitize a string for safe use.

    Args:
        value: String to sanitize
        max_length: Maximum length of the string

    Returns:
        Sanitized string
    """
    if not isinstance(value, str):
        value = str(value)

    # Strip whitespace
    value = value.strip()

    # Truncate to max length
    if len(value) > max_length:
        value = value[:max_length]

    return value


def format_timestamp(dt: datetime | None = None, iso_format: bool = True) -> str:
    """
    Format a datetime as a timestamp string.

    Args:
        dt: Datetime to format (defaults to current time)
        iso_format: Whether to use ISO format

    Returns:
        Formatted timestamp string
    """
    if dt is None:
        dt = datetime.utcnow()

    if iso_format:
        return dt.isoformat()

    return dt.strftime("%Y-%m-%d %H:%M:%S UTC")


def parse_timestamp(timestamp: str) -> datetime:
    """
    Parse a timestamp string into a datetime.

    Args:
        timestamp: Timestamp string to parse

    Returns:
        Parsed datetime

    Raises:
        ValueError: If timestamp cannot be parsed
    """
    try:
        # Try ISO format first
        return datetime.fromisoformat(timestamp)
    except ValueError:
        # Fall back to common formats
        for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d", "%Y-%m-%dT%H:%M:%S"):
            try:
                return datetime.strptime(timestamp, fmt)
            except ValueError:
                continue
        raise ValueError(f"Unable to parse timestamp: {timestamp}")


def truncate_string(value: str, max_length: int, suffix: str = "...") -> str:
    """
    Truncate a string to a maximum length.

    Args:
        value: String to truncate
        max_length: Maximum length
        suffix: Suffix to add if truncated

    Returns:
        Truncated string
    """
    if len(value) <= max_length:
        return value

    truncated = value[: max_length - len(suffix)]
    return truncated + suffix


@contextmanager
def timer(name: str = "operation", logger: Any | None = None) -> Any:
    """
    Context manager for timing operations.

    Args:
        name: Name of the operation
        logger: Optional logger instance

    Yields:
        None
    """
    start = time.monotonic()
    try:
        yield
    finally:
        duration = time.monotonic() - start
        message = f"{name} completed in {duration:.4f}s"
        if logger:
            logger.info(message)
        else:
            print(message)


@asynccontextmanager
async def async_timer(name: str = "operation", logger: Any | None = None) -> AsyncGenerator[None, None]:
    """
    Async context manager for timing operations.

    Args:
        name: Name of the operation
        logger: Optional logger instance

    Yields:
        None
    """
    start = time.monotonic()
    try:
        yield
    finally:
        duration = time.monotonic() - start
        message = f"{name} completed in {duration:.4f}s"
        if logger:
            logger.info(message)
        else:
            print(message)


class LRUCache(Generic[T]):
    """
    Simple LRU (Least Recently Used) cache implementation.

    Args:
        max_size: Maximum number of items to cache
    """

    def __init__(self, max_size: int = 128) -> None:
        self.max_size = max_size
        self.cache: dict[str, tuple[T, float]] = {}

    def get(self, key: str, default: T | None = None) -> T | None:
        """
        Get item from cache.

        Args:
            key: Cache key
            default: Default value if key not found

        Returns:
            Cached item or default
        """
        if key not in self.cache:
            return default

        value, _ = self.cache[key]
        # Update access time
        self.cache[key] = (value, time.monotonic())
        return value

    def set(self, key: str, value: T) -> None:
        """
        Set item in cache.

        Args:
            key: Cache key
            value: Value to cache
        """
        # Remove oldest item if at capacity
        if len(self.cache) >= self.max_size and key not in self.cache:
            oldest_key = min(self.cache, key=lambda k: self.cache[k][1])
            del self.cache[oldest_key]

        self.cache[key] = (value, time.monotonic())

    def clear(self) -> None:
        """Clear all items from cache."""
        self.cache.clear()

    def size(self) -> int:
        """Get current cache size."""
        return len(self.cache)
