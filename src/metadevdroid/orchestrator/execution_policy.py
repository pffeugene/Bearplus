"""Execution policy management for workflow stages."""

from dataclasses import dataclass
from typing import List, Optional
import asyncio
import random

from metadevdroid.core.logging import get_logger

logger = get_logger(__name__)


@dataclass
class RetryConfig:
    """Configuration for retry policies."""
    max_attempts: int = 3
    backoff_base: float = 1.0
    backoff_factor: float = 2.0
    backoff_jitter: float = 0.1
    timeout: Optional[float] = None
    retry_on_exceptions: tuple = (Exception,)


class ExecutionPolicy:
    """Manages execution policies including retries and timeouts for workflow stages."""
    
    def __init__(self, config: RetryConfig):
        """Initialize execution policy.
        
        Args:
            config: Retry configuration
        """
        self.config = config
        self.attempt_count = 0
        self.backoff_delays: List[float] = []
        
        logger.debug(f"ExecutionPolicy initialized with config: {config}")
    
    def should_retry(self) -> bool:
        """Check if execution should be retried.
        
        Returns:
            True if retries are available, False otherwise
        """
        return self.attempt_count < self.config.max_attempts
    
    def get_next_delay(self) -> float:
        """Get the delay for the next retry attempt.
        
        Returns:
            Delay in seconds for next retry
        """
        if self.attempt_count == 0:
            # First retry (after initial attempt)
            delay = self.config.backoff_base
        else:
            # Exponential backoff
            delay = self.config.backoff_base * (
                self.config.backoff_factor ** (self.attempt_count - 1)
            )
        
        # Add jitter to prevent thundering herd
        if self.config.backoff_jitter > 0:
            jitter_range = delay * self.config.backoff_jitter
            jitter = random.uniform(-jitter_range, jitter_range)
            delay += jitter
        
        self.backoff_delays.append(delay)
        logger.debug(f"Next retry delay: {delay:.2f}s (attempt {self.attempt_count + 1})")
        
        return max(0, delay)
    
    async def execute_with_retry(
        self,
        func,
        *args,
        **kwargs
    ):
        """Execute function with retry policy.
        
        Args:
            func: Function to execute
            *args: Function arguments
            **kwargs: Function keyword arguments
            
        Returns:
            Function result
            
        Raises:
            Last exception if all retries are exhausted
        """
        last_exception = None
        
        while True:
            self.attempt_count += 1
            logger.debug(f"Execution attempt {self.attempt_count}")
            
            try:
                if self.config.timeout:
                    result = await asyncio.wait_for(
                        func(*args, **kwargs),
                        timeout=self.config.timeout
                    )
                else:
                    result = await func(*args, **kwargs)
                
                logger.debug(f"Execution succeeded on attempt {self.attempt_count}")
                return result
                
            except self.config.retry_on_exceptions as e:
                last_exception = e
                logger.warning(
                    f"Execution failed on attempt {self.attempt_count}: {e}"
                )
                
                if not self.should_retry():
                    logger.error(
                        f"Max retries ({self.config.max_attempts}) exceeded. "
                        f"Last error: {e}"
                    )
                    raise e
                
                delay = self.get_next_delay()
                logger.info(f"Retrying in {delay:.2f}s...")
                await asyncio.sleep(delay)
    
    async def execute_sync_with_retry(
        self,
        func,
        *args,
        **kwargs
    ):
        """Execute synchronous function with retry policy.
        
        Args:
            func: Function to execute
            *args: Function arguments
            **kwargs: Function keyword arguments
            
        Returns:
            Function result
            
        Raises:
            Last exception if all retries are exhausted
        """
        last_exception = None
        
        while True:
            self.attempt_count += 1
            logger.debug(f"Execution attempt {self.attempt_count}")
            
            try:
                if self.config.timeout:
                    result = await asyncio.wait_for(
                        asyncio.get_event_loop().run_in_executor(
                            None, func, *args, **kwargs
                        ),
                        timeout=self.config.timeout
                    )
                else:
                    result = func(*args, **kwargs)
                
                logger.debug(f"Execution succeeded on attempt {self.attempt_count}")
                return result
                
            except self.config.retry_on_exceptions as e:
                last_exception = e
                logger.warning(
                    f"Execution failed on attempt {self.attempt_count}: {e}"
                )
                
                if not self.should_retry():
                    logger.error(
                        f"Max retries ({self.config.max_attempts}) exceeded. "
                        f"Last error: {e}"
                    )
                    raise e
                
                delay = self.get_next_delay()
                logger.info(f"Retrying in {delay:.2f}s...")
                await asyncio.sleep(delay)
    
    def get_attempt_stats(self) -> dict:
        """Get execution attempt statistics.
        
        Returns:
            Dictionary with attempt statistics
        """
        return {
            "total_attempts": self.attempt_count,
            "max_attempts": self.config.max_attempts,
            "backoff_delays": self.backoff_delays.copy(),
            "remaining_retries": max(0, self.config.max_attempts - self.attempt_count),
            "can_retry": self.should_retry(),
            "timeout": self.config.timeout
        }
    
    def reset(self) -> None:
        """Reset execution policy state."""
        self.attempt_count = 0
        self.backoff_delays.clear()
        logger.debug("ExecutionPolicy reset")


class ExecutionMetrics:
    """Tracks execution metrics for a workflow stage."""
    
    def __init__(self):
        """Initialize execution metrics."""
        self.total_executions = 0
        self.successful_executions = 0
        self.failed_executions = 0
        self.total_retry_attempts = 0
        self.total_execution_time = 0.0
        self.last_execution_time = None
        self.last_success_time = None
        self.last_failure_time = None
    
    def record_execution(
        self,
        success: bool,
        execution_time: float,
        retry_attempts: int = 0
    ) -> None:
        """Record execution result.
        
        Args:
            success: Whether execution was successful
            execution_time: Time taken for execution
            retry_attempts: Number of retry attempts made
        """
        self.total_executions += 1
        self.total_execution_time += execution_time
        self.last_execution_time = execution_time
        
        if success:
            self.successful_executions += 1
            self.last_success_time = execution_time
        else:
            self.failed_executions += 1
            self.last_failure_time = execution_time
        
        self.total_retry_attempts += retry_attempts
    
    def get_success_rate(self) -> float:
        """Get success rate percentage.
        
        Returns:
            Success rate as percentage (0-100)
        """
        if self.total_executions == 0:
            return 0.0
        return (self.successful_executions / self.total_executions) * 100
    
    def get_average_execution_time(self) -> float:
        """Get average execution time.
        
        Returns:
            Average execution time in seconds
        """
        if self.total_executions == 0:
            return 0.0
        return self.total_execution_time / self.total_executions
    
    def get_metrics_summary(self) -> dict:
        """Get complete metrics summary.
        
        Returns:
            Dictionary with all metrics
        """
        return {
            "total_executions": self.total_executions,
            "successful_executions": self.successful_executions,
            "failed_executions": self.failed_executions,
            "success_rate": self.get_success_rate(),
            "total_retry_attempts": self.total_retry_attempts,
            "total_execution_time": self.total_execution_time,
            "average_execution_time": self.get_average_execution_time(),
            "last_execution_time": self.last_execution_time,
            "last_success_time": self.last_success_time,
            "last_failure_time": self.last_failure_time
        }