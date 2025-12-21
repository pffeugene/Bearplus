"""Circuit breaker implementation for workflow orchestration."""

from datetime import datetime, timedelta
from enum import Enum
from typing import Optional, Dict, Any
import asyncio
import threading

from metadevdroid.core.logging import get_logger

logger = get_logger(__name__)


class CircuitBreakerState(Enum):
    """Circuit breaker states."""
    CLOSED = "closed"      # Normal operation
    OPEN = "open"          # Blocking requests
    HALF_OPEN = "half_open"  # Testing if service recovered


class CircuitBreaker:
    """Circuit breaker that opens after consecutive failures within a time window."""
    
    def __init__(
        self,
        name: str,
        failure_threshold: int = 5,
        recovery_timeout: int = 60,
        success_threshold: int = 3,
        sliding_window: int = 300
    ):
        """Initialize circuit breaker.
        
        Args:
            name: Unique identifier for the circuit breaker
            failure_threshold: Number of consecutive failures to trigger open state
            recovery_timeout: Time in seconds before attempting recovery
            success_threshold: Number of consecutive successes in half-open state to close
            sliding_window: Time window in seconds for tracking failures
        """
        self.name = name
        self.failure_threshold = failure_threshold
        self.recovery_timeout = recovery_timeout
        self.success_threshold = success_threshold
        self.sliding_window = sliding_window
        
        # State management
        self._state = CircuitBreakerState.CLOSED
        self._lock = threading.Lock()
        self._last_failure_time: Optional[datetime] = None
        self._failure_count = 0
        self._success_count = 0
        self._failure_times: list[datetime] = []
        
        logger.info(f"Circuit breaker '{name}' initialized")
    
    @property
    def state(self) -> CircuitBreakerState:
        """Get current circuit breaker state."""
        with self._lock:
            # Check if we should transition from OPEN to HALF_OPEN
            if self._state == CircuitBreakerState.OPEN:
                if self._should_attempt_recovery():
                    self._transition_to_half_open()
                    logger.info(f"Circuit breaker '{self.name}' transitioning to HALF_OPEN")
            
            return self._state
    
    def call(self, func, *args, **kwargs):
        """Execute function through circuit breaker protection.
        
        Args:
            func: Function to execute
            *args: Function arguments
            **kwargs: Function keyword arguments
            
        Returns:
            Function result
            
        Raises:
            Exception: Original exception if circuit breaker is closed or half-open
            RuntimeError: If circuit breaker is open
        """
        if self.state == CircuitBreakerState.OPEN:
            raise RuntimeError(
                f"Circuit breaker '{self.name}' is OPEN. "
                f"Last failure: {self._last_failure_time}, "
                f"Failure count: {self._failure_count}"
            )
        
        try:
            result = func(*args, **kwargs)
            self._on_success()
            return result
        except Exception as e:
            self._on_failure()
            raise e
    
    async def acall(self, func, *args, **kwargs):
        """Execute async function through circuit breaker protection.
        
        Args:
            func: Async function to execute
            *args: Function arguments
            **kwargs: Function keyword arguments
            
        Returns:
            Function result
            
        Raises:
            Exception: Original exception if circuit breaker is closed or half-open
            RuntimeError: If circuit breaker is open
        """
        if self.state == CircuitBreakerState.OPEN:
            raise RuntimeError(
                f"Circuit breaker '{self.name}' is OPEN. "
                f"Last failure: {self._last_failure_time}, "
                f"Failure count: {self._failure_count}"
            )
        
        try:
            result = await func(*args, **kwargs)
            self._on_success()
            return result
        except Exception as e:
            self._on_failure()
            raise e
    
    def _on_success(self) -> None:
        """Handle successful execution."""
        with self._lock:
            if self._state == CircuitBreakerState.HALF_OPEN:
                self._success_count += 1
                if self._success_count >= self.success_threshold:
                    self._transition_to_closed()
                    logger.info(f"Circuit breaker '{self.name}' recovered to CLOSED")
            else:
                self._reset_failure_tracking()
    
    def _on_failure(self) -> None:
        """Handle failed execution."""
        with self._lock:
            now = datetime.now()
            self._failure_times.append(now)
            self._failure_count += 1
            self._last_failure_time = now
            
            # Clean up old failures outside sliding window
            self._cleanup_old_failures()
            
            if self._state == CircuitBreakerState.CLOSED:
                # Check if we've exceeded failure threshold
                recent_failures = len(self._failure_times)
                if recent_failures >= self.failure_threshold:
                    self._transition_to_open()
                    logger.warning(
                        f"Circuit breaker '{self.name}' opening due to {recent_failures} "
                        f"failures in sliding window"
                    )
            elif self._state == CircuitBreakerState.HALF_OPEN:
                # Any failure in half-open state goes back to open
                self._transition_to_open()
                logger.warning(
                    f"Circuit breaker '{self.name}' returning to OPEN after failure in HALF_OPEN"
                )
    
    def _should_attempt_recovery(self) -> bool:
        """Check if enough time has passed to attempt recovery."""
        if not self._last_failure_time:
            return False
        
        elapsed = datetime.now() - self._last_failure_time
        return elapsed.total_seconds() >= self.recovery_timeout
    
    def _transition_to_open(self) -> None:
        """Transition circuit breaker to OPEN state."""
        self._state = CircuitBreakerState.OPEN
        self._success_count = 0
        logger.warning(f"Circuit breaker '{self.name}' transitioned to OPEN")
    
    def _transition_to_half_open(self) -> None:
        """Transition circuit breaker to HALF_OPEN state."""
        self._state = CircuitBreakerState.HALF_OPEN
        self._success_count = 0
        logger.info(f"Circuit breaker '{self.name}' transitioned to HALF_OPEN")
    
    def _transition_to_closed(self) -> None:
        """Transition circuit breaker to CLOSED state."""
        self._state = CircuitBreakerState.CLOSED
        self._reset_failure_tracking()
        logger.info(f"Circuit breaker '{self.name}' transitioned to CLOSED")
    
    def _reset_failure_tracking(self) -> None:
        """Reset failure tracking counters."""
        self._failure_count = 0
        self._success_count = 0
        self._failure_times.clear()
        self._last_failure_time = None
    
    def _cleanup_old_failures(self) -> None:
        """Remove failures outside the sliding window."""
        cutoff_time = datetime.now() - timedelta(seconds=self.sliding_window)
        self._failure_times = [
            failure_time for failure_time in self._failure_times
            if failure_time > cutoff_time
        ]
    
    def get_stats(self) -> Dict[str, Any]:
        """Get circuit breaker statistics.
        
        Returns:
            Dictionary containing circuit breaker stats
        """
        with self._lock:
            return {
                "name": self.name,
                "state": self._state.value,
                "failure_count": self._failure_count,
                "success_count": self._success_count,
                "last_failure_time": self._last_failure_time.isoformat() if self._last_failure_time else None,
                "recent_failures": len(self._failure_times),
                "failure_threshold": self.failure_threshold,
                "recovery_timeout": self.recovery_timeout,
                "success_threshold": self.success_threshold,
                "sliding_window": self.sliding_window
            }
    
    def reset(self) -> None:
        """Manually reset circuit breaker to closed state."""
        with self._lock:
            self._transition_to_closed()
            logger.info(f"Circuit breaker '{self.name}' manually reset")