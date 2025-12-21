"""Error handler for orchestrator workflow stages."""

from typing import Dict, Any, Optional, Callable, Union
from datetime import datetime
import traceback
import asyncio

from metadevdroid.core.logging import get_logger
from metadevdroid.core.exceptions import MetaDevDroidException

logger = get_logger(__name__)


class ErrorContext:
    """Context information for error handling."""
    
    def __init__(
        self,
        pipeline_id: str,
        stage_id: str,
        stage_name: str,
        error: Exception,
        error_type: str,
        execution_metadata: Optional[Dict[str, Any]] = None,
        retry_count: int = 0,
        max_retries: int = 3
    ):
        """Initialize error context.
        
        Args:
            pipeline_id: Pipeline identifier
            stage_id: Stage identifier  
            stage_name: Stage name
            error: The actual exception
            error_type: Type/category of error
            execution_metadata: Additional execution metadata
            retry_count: Current retry attempt count
            max_retries: Maximum retry attempts allowed
        """
        self.pipeline_id = pipeline_id
        self.stage_id = stage_id
        self.stage_name = stage_name
        self.error = error
        self.error_type = error_type
        self.execution_metadata = execution_metadata or {}
        self.retry_count = retry_count
        self.max_retries = max_retries
        self.timestamp = datetime.now()
        self.traceback = traceback.format_exc()
        
        # Extract error details
        self.error_message = str(error)
        self.error_code = getattr(error, 'code', None)
        
    def to_dict(self) -> Dict[str, Any]:
        """Convert error context to dictionary.
        
        Returns:
            Dictionary representation of error context
        """
        return {
            "pipeline_id": self.pipeline_id,
            "stage_id": self.stage_id,
            "stage_name": self.stage_name,
            "error_type": self.error_type,
            "error_message": self.error_message,
            "error_code": self.error_code,
            "retry_count": self.retry_count,
            "max_retries": self.max_retries,
            "timestamp": self.timestamp.isoformat(),
            "traceback": self.traceback,
            "execution_metadata": self.execution_metadata
        }


class ErrorHandler:
    """Handles errors in workflow stages with telemetry and status updates."""
    
    def __init__(
        self,
        telemetry_callback: Optional[Callable[[Dict[str, Any]], None]] = None,
        status_update_callback: Optional[Callable[[str, Dict[str, Any]], None]] = None
    ):
        """Initialize error handler.
        
        Args:
            telemetry_callback: Function to call for telemetry data
            status_update_callback: Function to call for run status updates
        """
        self.telemetry_callback = telemetry_callback
        self.status_update_callback = status_update_callback
        
        # Error statistics
        self.error_counts = {}
        self.last_error_times = {}
        self.error_history = []
        
        logger.debug("ErrorHandler initialized")
    
    async def handle_error(
        self,
        error_context: ErrorContext,
        stage_state: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Handle an error from a workflow stage.
        
        Args:
            error_context: Error context information
            stage_state: Current stage state
            
        Returns:
            Error handling result
        """
        logger.error(
            f"Handling error in stage '{error_context.stage_name}' "
            f"(pipeline: {error_context.pipeline_id}): {error_context.error_message}"
        )
        
        # Update error statistics
        await self._update_error_statistics(error_context)
        
        # Generate telemetry
        telemetry_data = await self._generate_telemetry(error_context, stage_state)
        
        # Update run status
        if self.status_update_callback:
            await self._update_run_status(error_context, stage_state, telemetry_data)
        
        # Send telemetry
        if self.telemetry_callback:
            await self._send_telemetry(telemetry_data)
        
        # Determine error handling strategy
        handling_result = await self._determine_handling_strategy(error_context)
        
        logger.info(
            f"Error handled for stage '{error_context.stage_name}': "
            f"strategy={handling_result['strategy']}"
        )
        
        return handling_result
    
    async def _update_error_statistics(self, error_context: ErrorContext) -> None:
        """Update internal error statistics.
        
        Args:
            error_context: Error context information
        """
        error_key = f"{error_context.stage_id}:{error_context.error_type}"
        
        # Increment error count
        self.error_counts[error_key] = self.error_counts.get(error_key, 0) + 1
        
        # Update last error time
        self.last_error_times[error_key] = error_context.timestamp
        
        # Add to error history
        self.error_history.append({
            "timestamp": error_context.timestamp.isoformat(),
            "pipeline_id": error_context.pipeline_id,
            "stage_id": error_context.stage_id,
            "error_type": error_context.error_type,
            "error_message": error_context.error_message
        })
        
        # Keep only recent errors (last 1000)
        if len(self.error_history) > 1000:
            self.error_history = self.error_history[-1000:]
        
        logger.debug(f"Updated error statistics for: {error_key}")
    
    async def _generate_telemetry(
        self,
        error_context: ErrorContext,
        stage_state: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Generate telemetry data for the error.
        
        Args:
            error_context: Error context information
            stage_state: Current stage state
            
        Returns:
            Telemetry data dictionary
        """
        telemetry = {
            "event_type": "workflow_error",
            "timestamp": error_context.timestamp.isoformat(),
            "pipeline_id": error_context.pipeline_id,
            "stage_id": error_context.stage_id,
            "stage_name": error_context.stage_name,
            "error_type": error_context.error_type,
            "error_message": error_context.error_message,
            "retry_count": error_context.retry_count,
            "max_retries": error_context.max_retries,
            "stage_state": stage_state,
            "execution_metadata": error_context.execution_metadata,
            "traceback": error_context.traceback
        }
        
        # Add error frequency information
        error_key = f"{error_context.stage_id}:{error_context.error_type}"
        if error_key in self.error_counts:
            telemetry["error_frequency"] = {
                "count": self.error_counts[error_key],
                "last_occurrence": self.last_error_times[error_key].isoformat()
            }
        
        return telemetry
    
    async def _update_run_status(
        self,
        error_context: ErrorContext,
        stage_state: Dict[str, Any],
        telemetry_data: Dict[str, Any]
    ) -> None:
        """Update run status through callback.
        
        Args:
            error_context: Error context information
            stage_state: Current stage state
            telemetry_data: Generated telemetry data
        """
        try:
            status_update = {
                "pipeline_id": error_context.pipeline_id,
                "stage_id": error_context.stage_id,
                "status": "failed",
                "error": error_context.to_dict(),
                "telemetry": telemetry_data,
                "updated_at": datetime.now().isoformat()
            }
            
            if asyncio.iscoroutinefunction(self.status_update_callback):
                await self.status_update_callback(error_context.pipeline_id, status_update)
            else:
                self.status_update_callback(error_context.pipeline_id, status_update)
            
            logger.debug(f"Updated run status for pipeline: {error_context.pipeline_id}")
            
        except Exception as e:
            logger.error(f"Failed to update run status: {e}")
    
    async def _send_telemetry(self, telemetry_data: Dict[str, Any]) -> None:
        """Send telemetry data through callback.
        
        Args:
            telemetry_data: Telemetry data to send
        """
        try:
            if asyncio.iscoroutinefunction(self.telemetry_callback):
                await self.telemetry_callback(telemetry_data)
            else:
                self.telemetry_callback(telemetry_data)
            
            logger.debug("Telemetry data sent successfully")
            
        except Exception as e:
            logger.error(f"Failed to send telemetry: {e}")
    
    async def _determine_handling_strategy(
        self,
        error_context: ErrorContext
    ) -> Dict[str, Any]:
        """Determine how to handle the error.
        
        Args:
            error_context: Error context information
            
        Returns:
            Handling strategy result
        """
        error_key = f"{error_context.stage_id}:{error_context.error_type}"
        error_count = self.error_counts.get(error_key, 0)
        
        # Determine if we should retry
        should_retry = (
            error_context.retry_count < error_context.max_retries
            and error_count <= error_context.max_retries
        )
        
        # Determine if error is critical (no retry)
        is_critical_error = (
            isinstance(error_context.error, MetaDevDroidException)
            and getattr(error_context.error, 'critical', False)
        )
        
        if is_critical_error:
            strategy = "critical_error_no_retry"
            action = "fail_pipeline"
        elif should_retry:
            strategy = "retry"
            action = "schedule_retry"
            retry_delay = min(60, 2 ** error_context.retry_count)  # Cap at 60s
        else:
            strategy = "max_retries_exceeded"
            action = "fail_stage"
        
        result = {
            "strategy": strategy,
            "action": action,
            "should_retry": should_retry,
            "retry_count": error_context.retry_count,
            "max_retries": error_context.max_retries
        }
        
        if should_retry and 'retry_delay' in locals():
            result["retry_delay"] = retry_delay
        
        return result
    
    def get_error_statistics(self) -> Dict[str, Any]:
        """Get comprehensive error statistics.
        
        Returns:
            Dictionary with error statistics
        """
        return {
            "total_errors": sum(self.error_counts.values()),
            "error_counts": self.error_counts.copy(),
            "error_history": self.error_history[-100:],  # Last 100 errors
            "unique_error_types": len(self.error_counts),
            "most_common_errors": sorted(
                self.error_counts.items(),
                key=lambda x: x[1],
                reverse=True
            )[:10]
        }
    
    def reset_statistics(self) -> None:
        """Reset error statistics."""
        self.error_counts.clear()
        self.last_error_times.clear()
        self.error_history.clear()
        logger.debug("ErrorHandler statistics reset")


class SharedMemory:
    """Shared memory interface for run status updates."""
    
    def __init__(self):
        """Initialize shared memory interface."""
        self.run_status_store = {}
        logger.debug("SharedMemory initialized")
    
    async def update_run_status(
        self,
        run_id: str,
        status_data: Dict[str, Any]
    ) -> None:
        """Update run status in shared memory.
        
        Args:
            run_id: Run identifier
            status_data: Status update data
        """
        self.run_status_store[run_id] = {
            **status_data,
            "updated_at": datetime.now().isoformat()
        }
        logger.debug(f"Updated run status for: {run_id}")
    
    async def get_run_status(self, run_id: str) -> Optional[Dict[str, Any]]:
        """Get run status from shared memory.
        
        Args:
            run_id: Run identifier
            
        Returns:
            Run status data or None if not found
        """
        return self.run_status_store.get(run_id)
    
    async def delete_run_status(self, run_id: str) -> bool:
        """Delete run status from shared memory.
        
        Args:
            run_id: Run identifier
            
        Returns:
            True if deleted, False if not found
        """
        if run_id in self.run_status_store:
            del self.run_status_store[run_id]
            logger.debug(f"Deleted run status for: {run_id}")
            return True
        return False
    
    def get_all_run_statuses(self) -> Dict[str, Dict[str, Any]]:
        """Get all run statuses.
        
        Returns:
            Dictionary of all run statuses
        """
        return self.run_status_store.copy()