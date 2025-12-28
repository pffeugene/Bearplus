"""Core utility functions and decorators for MetaDevDroid."""

import asyncio
import functools
import random
import time
from contextlib import asynccontextmanager, contextmanager
from typing import Any, Callable, Dict, Optional, TypeVar, cast

from metadevdroid.core.exceptions import MetaDevDroidRuntimeError, ValidationError
from metadevdroid.core.logging import get_logger

logger = get_logger(__name__)

T = TypeVar("T")
F = TypeVar("F", bound=Callable[..., Any])


class RateLimiter:
    """Rate limiter with token bucket algorithm."""

    def __init__(self, rate: int, per: float = 1.0) -> None:
        """Initialize rate limiter.

        Args:
            rate: Number of tokens per time period
            per: Time period in seconds
        """
        self.rate = rate
        self.per = per
        self.allowance = rate
        self.last_check = time.time()

    async def acquire(self) -> bool:
        """Acquire a token from the bucket.

        Returns:
            True if token acquired, False otherwise
        """
        current = time.time()
        time_passed = current - self.last_check
        self.last_check = current
        self.allowance += time_passed * (self.rate / self.per)

        if self.allowance > self.rate:
            self.allowance = self.rate

        if self.allowance < 1.0:
            return False

        self.allowance -= 1.0
        return True

    async def wait(self) -> None:
        """Wait until a token is available."""
        while not await self.acquire():
            await asyncio.sleep(0.1)


class AsyncTimer:
    """Context manager for timing async operations."""

    def __init__(self, name: str = "operation", log_result: bool = True) -> None:
        """Initialize timer.

        Args:
            name: Name of the operation being timed
            log_result: Whether to log the result
        """
        self.name = name
        self.log_result = log_result
        self.start_time: Optional[float] = None
        self.end_time: Optional[float] = None
        self.elapsed: Optional[float] = None

    async def __aenter__(self) -> "AsyncTimer":
        """Start the timer."""
        self.start_time = time.time()
        return self

    async def __aexit__(self, exc_type: Any, exc_val: Any, exc_tb: Any) -> None:
        """Stop the timer and log result."""
        self.end_time = time.time()
        if self.start_time:
            self.elapsed = self.end_time - self.start_time
            if self.log_result:
                logger.info(f"{self.name} completed in {self.elapsed:.3f}s")


@contextmanager
def timer(name: str = "operation", log_result: bool = True):
    """Context manager for timing synchronous operations.

    Args:
        name: Name of the operation being timed
        log_result: Whether to log the result

    Yields:
        Timer instance
    """
    start_time = time.time()
    try:
        yield
    finally:
        elapsed = time.time() - start_time
        if log_result:
            logger.info(f"{name} completed in {elapsed:.3f}s")


def retry(
    max_attempts: int = 3,
    backoff_base: float = 2.0,
    backoff_factor: float = 0.1,
    exceptions: tuple = (Exception,),
    on_retry: Optional[Callable[[Exception, int], None]] = None,
) -> Callable[[F], F]:
    """Decorator for retrying functions with exponential backoff.

    Backoff uses the formula::

        delay = backoff_factor * (backoff_base ** (attempt - 1))

    Args:
        max_attempts: Maximum number of retry attempts
        backoff_base: Exponential base (e.g., 2.0)
        backoff_factor: Initial delay in seconds
        exceptions: Tuple of exceptions to catch and retry
        on_retry: Optional callback function called on retry

    Returns:
        Decorated function
    """

    def decorator(func: F) -> F:
        @functools.wraps(func)
        def sync_wrapper(*args: Any, **kwargs: Any) -> Any:
            last_exception = None
            for attempt in range(1, max_attempts + 1):
                try:
                    return func(*args, **kwargs)
                except exceptions as e:
                    last_exception = e
                    if attempt == max_attempts:
                        logger.error(
                            f"Function {func.__name__} failed after {max_attempts} attempts",
                            error=str(e),
                        )
                        raise

                    delay = backoff_factor * (backoff_base ** (attempt - 1))
                    jitter = random.uniform(0, delay * 0.1)
                    total_wait = delay + jitter

                    logger.warning(
                        f"Attempt {attempt}/{max_attempts} failed for {func.__name__}, "
                        f"retrying in {total_wait:.2f}s",
                        error=str(e),
                    )

                    if on_retry:
                        on_retry(e, attempt)

                    time.sleep(total_wait)

            raise last_exception or MetaDevDroidRuntimeError("Retry failed")

        @functools.wraps(func)
        async def async_wrapper(*args: Any, **kwargs: Any) -> Any:
            last_exception = None
            for attempt in range(1, max_attempts + 1):
                try:
                    return await func(*args, **kwargs)
                except exceptions as e:
                    last_exception = e
                    if attempt == max_attempts:
                        logger.error(
                            f"Function {func.__name__} failed after {max_attempts} attempts",
                            error=str(e),
                        )
                        raise

                    delay = backoff_factor * (backoff_base ** (attempt - 1))
                    jitter = random.uniform(0, delay * 0.1)
                    total_wait = delay + jitter

                    logger.warning(
                        f"Attempt {attempt}/{max_attempts} failed for {func.__name__}, "
                        f"retrying in {total_wait:.2f}s",
                        error=str(e),
                    )

                    if on_retry:
                        on_retry(e, attempt)

                    await asyncio.sleep(total_wait)

            raise last_exception or MetaDevDroidRuntimeError("Retry failed")

        if asyncio.iscoroutinefunction(func):
            return cast(F, async_wrapper)
        return cast(F, sync_wrapper)

    return decorator


def timed(log_args: bool = False, log_result: bool = False) -> Callable[[F], F]:
    """Decorator for timing function execution.

    Args:
        log_args: Whether to log function arguments
        log_result: Whether to log function result

    Returns:
        Decorated function
    """

    def decorator(func: F) -> F:
        @functools.wraps(func)
        def sync_wrapper(*args: Any, **kwargs: Any) -> Any:
            start_time = time.time()
            func_name = func.__name__

            log_data: Dict[str, Any] = {"function": func_name}
            if log_args:
                log_data["args"] = str(args)[:100]
                log_data["kwargs"] = str(kwargs)[:100]

            try:
                result = func(*args, **kwargs)
                elapsed = time.time() - start_time

                log_data["duration"] = f"{elapsed:.3f}s"
                if log_result:
                    log_data["result"] = str(result)[:100]

                logger.info(f"{func_name} executed", **log_data)
                return result
            except Exception as e:
                elapsed = time.time() - start_time
                log_data["duration"] = f"{elapsed:.3f}s"
                log_data["error"] = str(e)
                logger.error(f"{func_name} failed", **log_data)
                raise

        @functools.wraps(func)
        async def async_wrapper(*args: Any, **kwargs: Any) -> Any:
            start_time = time.time()
            func_name = func.__name__

            log_data: Dict[str, Any] = {"function": func_name}
            if log_args:
                log_data["args"] = str(args)[:100]
                log_data["kwargs"] = str(kwargs)[:100]

            try:
                result = await func(*args, **kwargs)
                elapsed = time.time() - start_time

                log_data["duration"] = f"{elapsed:.3f}s"
                if log_result:
                    log_data["result"] = str(result)[:100]

                logger.info(f"{func_name} executed", **log_data)
                return result
            except Exception as e:
                elapsed = time.time() - start_time
                log_data["duration"] = f"{elapsed:.3f}s"
                log_data["error"] = str(e)
                logger.error(f"{func_name} failed", **log_data)
                raise

        if asyncio.iscoroutinefunction(func):
            return cast(F, async_wrapper)
        return cast(F, sync_wrapper)

    return decorator


@asynccontextmanager
async def async_timeout(seconds: float, operation: str = "operation"):
    """Async context manager for timing out operations.

    Compatible with Python 3.10+.

    Args:
        seconds: Timeout in seconds
        operation: Name of the operation for error messages

    Yields:
        None

    Raises:
        MetaDevDroidRuntimeError: If operation times out
    """
    loop = asyncio.get_running_loop()
    task = asyncio.current_task()
    if task is None:
        yield
        return

    timed_out = False

    def _cancel() -> None:
        nonlocal timed_out
        timed_out = True
        task.cancel()

    handle = loop.call_later(seconds, _cancel)
    try:
        yield
    except asyncio.CancelledError as e:
        if timed_out:
            raise MetaDevDroidRuntimeError(
                f"{operation} timed out after {seconds}s",
                context={"operation": operation, "timeout_seconds": seconds},
                cause=e,
            )
        raise
    finally:
        handle.cancel()


def validate_type(value: Any, expected_type: type, field_name: str = "value") -> None:
    """Validate that a value is of the expected type.

    Args:
        value: Value to validate
        expected_type: Expected type
        field_name: Name of the field for error messages

    Raises:
        ValidationError: If value is not of expected type
    """
    if not isinstance(value, expected_type):
        raise ValidationError(
            f"{field_name} must be of type {expected_type.__name__}",
            context={
                "field": field_name,
                "value": str(value),
                "expected_type": expected_type.__name__,
                "actual_type": type(value).__name__,
            },
        )


def validate_not_none(value: Any, field_name: str = "value") -> None:
    """Validate that a value is not None.

    Args:
        value: Value to validate
        field_name: Name of the field for error messages

    Raises:
        ValidationError: If value is None
    """
    if value is None:
        raise ValidationError(
            f"{field_name} cannot be None",
            context={"field": field_name},
        )


def validate_not_empty(value: str, field_name: str = "value") -> None:
    """Validate that a string is not empty.

    Args:
        value: String to validate
        field_name: Name of the field for error messages

    Raises:
        ValidationError: If string is empty
    """
    if not value or not value.strip():
        raise ValidationError(
            f"{field_name} cannot be empty",
            context={"field": field_name},
        )


def validate_range(
    value: float,
    min_value: Optional[float] = None,
    max_value: Optional[float] = None,
    field_name: str = "value",
) -> None:
    """Validate that a numeric value is within range.

    Args:
        value: Value to validate
        min_value: Minimum allowed value (inclusive)
        max_value: Maximum allowed value (inclusive)
        field_name: Name of the field for error messages

    Raises:
        ValidationError: If value is out of range
    """
    if min_value is not None and value < min_value:
        raise ValidationError(
            f"{field_name} must be >= {min_value}",
            context={"field": field_name, "value": value, "min_value": min_value},
        )

    if max_value is not None and value > max_value:
        raise ValidationError(
            f"{field_name} must be <= {max_value}",
            context={"field": field_name, "value": value, "max_value": max_value},
        )


def safe_dict_get(
    data: Dict[str, Any],
    key: str,
    default: Any = None,
    required: bool = False,
) -> Any:
    """Safely get a value from a dictionary.

    Args:
        data: Dictionary to get value from
        key: Key to retrieve
        default: Default value if key not found
        required: Whether key is required

    Returns:
        Value from dictionary or default

    Raises:
        ValidationError: If required key is missing
    """
    if required and key not in data:
        raise ValidationError(
            f"Required key '{key}' not found in dictionary",
            context={"field": key, "keys": list(data.keys())},
        )

    return data.get(key, default)


def format_duration(seconds: float) -> str:
    """Format duration in seconds to human-readable string.

    Args:
        seconds: Duration in seconds

    Returns:
        Formatted duration string
    """
    if seconds < 1:
        return f"{seconds * 1000:.0f}ms"
    elif seconds < 60:
        return f"{seconds:.2f}s"
    elif seconds < 3600:
        minutes = seconds / 60
        return f"{minutes:.1f}m"
    else:
        hours = seconds / 3600
        return f"{hours:.1f}h"


def truncate_string(text: str, max_length: int = 100, suffix: str = "...") -> str:
    """Truncate a string to a maximum length.

    Args:
        text: String to truncate
        max_length: Maximum length
        suffix: Suffix to append if truncated

    Returns:
        Truncated string
    """
    if len(text) <= max_length:
        return text

    return text[: max_length - len(suffix)] + suffix
