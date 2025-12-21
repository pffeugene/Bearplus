"""Tests for orchestrator components."""

import pytest
import asyncio
from datetime import datetime, timedelta
from unittest.mock import Mock, AsyncMock, patch, call

from metadevdroid.orchestrator.circuit_breaker import CircuitBreaker, CircuitBreakerState
from metadevdroid.orchestrator.execution_policy import ExecutionPolicy, RetryConfig, ExecutionMetrics
from metadevdroid.orchestrator.workflow_graph import WorkflowGraph, WorkflowStage, StageState
from metadevdroid.orchestrator.error_handler import ErrorHandler, ErrorContext, SharedMemory


class TestCircuitBreaker:
    """Test CircuitBreaker functionality."""
    
    def test_initialization(self):
        """Test circuit breaker initialization."""
        breaker = CircuitBreaker("test", failure_threshold=3, recovery_timeout=30)
        assert breaker.name == "test"
        assert breaker.failure_threshold == 3
        assert breaker.recovery_timeout == 30
        assert breaker.state == CircuitBreakerState.CLOSED
    
    def test_closed_state_operations(self):
        """Test operations in CLOSED state."""
        breaker = CircuitBreaker("test", failure_threshold=2)
        
        # Successful call should work
        result = breaker.call(lambda: "success")
        assert result == "success"
        assert breaker.state == CircuitBreakerState.CLOSED
        
        # First failure should not open
        breaker.call(lambda: exec('raise Exception("test error")'))
        assert breaker.state == CircuitBreakerState.CLOSED
        
        # Second failure should open
        breaker.call(lambda: exec('raise Exception("test error")'))
        assert breaker.state == CircuitBreakerState.OPEN
    
    def test_open_state_operations(self):
        """Test operations in OPEN state."""
        breaker = CircuitBreaker("test", failure_threshold=1)
        breaker._transition_to_open()
        
        assert breaker.state == CircuitBreakerState.OPEN
        
        # Should raise RuntimeError when open
        with pytest.raises(RuntimeError, match="Circuit breaker .* is OPEN"):
            breaker.call(lambda: "success")
    
    @pytest.mark.asyncio
    async def test_half_open_state_recovery(self):
        """Test HALF_OPEN state recovery."""
        breaker = CircuitBreaker("test", failure_threshold=1, recovery_timeout=0.1)
        breaker._transition_to_open()
        breaker._last_failure_time = datetime.now() - timedelta(seconds=0.2)
        
        # Should transition to HALF_OPEN after timeout
        breaker.state == CircuitBreakerState.HALF_OPEN
        
        # Successful call should close breaker
        breaker._on_success()
        assert breaker.state == CircuitBreakerState.CLOSED
    
    def test_get_stats(self):
        """Test getting circuit breaker statistics."""
        breaker = CircuitBreaker("test")
        breaker.call(lambda: exec('raise Exception("test")'))
        
        stats = breaker.get_stats()
        assert stats["name"] == "test"
        assert stats["state"] == "closed"  # May not have reached threshold yet
        assert "failure_threshold" in stats
    
    def test_reset(self):
        """Test manual reset."""
        breaker = CircuitBreaker("test")
        breaker._transition_to_open()
        
        breaker.reset()
        assert breaker.state == CircuitBreakerState.CLOSED
        assert breaker._failure_count == 0


class TestExecutionPolicy:
    """Test ExecutionPolicy functionality."""
    
    def test_retry_config(self):
        """Test retry configuration."""
        config = RetryConfig(max_attempts=5, backoff_base=2.0, timeout=30.0)
        policy = ExecutionPolicy(config)
        
        assert policy.config.max_attempts == 5
        assert policy.config.backoff_base == 2.0
        assert policy.config.timeout == 30.0
    
    def test_should_retry(self):
        """Test retry decision logic."""
        config = RetryConfig(max_attempts=3)
        policy = ExecutionPolicy(config)
        
        # Should retry within limits
        assert policy.should_retry() is True
        policy.attempt_count = 2
        assert policy.should_retry() is True
        
        # Should not retry after limit
        policy.attempt_count = 3
        assert policy.should_retry() is False
    
    def test_get_next_delay(self):
        """Test retry delay calculation."""
        config = RetryConfig(max_attempts=3, backoff_base=1.0, backoff_factor=2.0)
        policy = ExecutionPolicy(config)
        
        # First retry delay
        delay1 = policy.get_next_delay()
        assert delay1 == 1.0
        
        # Second retry delay (exponential)
        delay2 = policy.get_next_delay()
        assert delay2 == 2.0
        
        # Third retry delay (exponential)
        delay3 = policy.get_next_delay()
        assert delay3 == 4.0
    
    @pytest.mark.asyncio
    async def test_execute_with_retry_success(self):
        """Test successful execution with retries."""
        config = RetryConfig(max_attempts=3)
        policy = ExecutionPolicy(config)
        
        call_count = 0
        async def successful_func():
            nonlocal call_count
            call_count += 1
            return f"success_{call_count}"
        
        result = await policy.execute_with_retry(successful_func)
        assert result == "success_1"
        assert call_count == 1
    
    @pytest.mark.asyncio
    async def test_execute_with_retry_eventual_success(self):
        """Test eventual success after retries."""
        config = RetryConfig(max_attempts=3, backoff_base=0.01)  # Fast backoff for testing
        policy = ExecutionPolicy(config)
        
        call_count = 0
        async def eventually_successful_func():
            nonlocal call_count
            call_count += 1
            if call_count < 3:
                raise Exception(f"failure_{call_count}")
            return f"success_{call_count}"
        
        result = await policy.execute_with_retry(eventually_successful_func)
        assert result == "success_3"
        assert call_count == 3
        assert len(policy.backoff_delays) == 2  # Two retries
    
    @pytest.mark.asyncio
    async def test_execute_with_retry_max_exceeded(self):
        """Test failure when max retries exceeded."""
        config = RetryConfig(max_attempts=2, backoff_base=0.01)
        policy = ExecutionPolicy(config)
        
        call_count = 0
        async def always_failing_func():
            nonlocal call_count
            call_count += 1
            raise Exception(f"failure_{call_count}")
        
        with pytest.raises(Exception, match="failure_2"):
            await policy.execute_with_retry(always_failing_func)
        
        assert call_count == 2  # Initial attempt + 1 retry
    
    def test_get_attempt_stats(self):
        """Test getting attempt statistics."""
        config = RetryConfig(max_attempts=3)
        policy = ExecutionPolicy(config)
        
        # Initial state
        stats = policy.get_attempt_stats()
        assert stats["total_attempts"] == 0
        assert stats["remaining_retries"] == 3
        assert stats["can_retry"] is True
        
        # After some attempts
        policy.attempt_count = 1
        stats = policy.get_attempt_stats()
        assert stats["total_attempts"] == 1
        assert stats["remaining_retries"] == 2


class TestExecutionMetrics:
    """Test ExecutionMetrics functionality."""
    
    def test_record_execution(self):
        """Test recording execution results."""
        metrics = ExecutionMetrics()
        
        metrics.record_execution(success=True, execution_time=1.5, retry_attempts=2)
        
        assert metrics.total_executions == 1
        assert metrics.successful_executions == 1
        assert metrics.total_execution_time == 1.5
        assert metrics.total_retry_attempts == 2
        
        metrics.record_execution(success=False, execution_time=2.0)
        
        assert metrics.total_executions == 2
        assert metrics.failed_executions == 1
    
    def test_success_rate(self):
        """Test success rate calculation."""
        metrics = ExecutionMetrics()
        
        # No executions
        assert metrics.get_success_rate() == 0.0
        
        # Some executions
        metrics.record_execution(success=True, execution_time=1.0)
        metrics.record_execution(success=True, execution_time=1.0)
        metrics.record_execution(success=False, execution_time=1.0)
        
        assert metrics.get_success_rate() == 66.67  # 2/3 * 100
    
    def test_average_execution_time(self):
        """Test average execution time calculation."""
        metrics = ExecutionMetrics()
        
        metrics.record_execution(success=True, execution_time=2.0)
        metrics.record_execution(success=True, execution_time=4.0)
        metrics.record_execution(success=True, execution_time=6.0)
        
        assert metrics.get_average_execution_time() == 4.0  # (2+4+6)/3
    
    def test_get_metrics_summary(self):
        """Test getting complete metrics summary."""
        metrics = ExecutionMetrics()
        metrics.record_execution(success=True, execution_time=1.0, retry_attempts=1)
        
        summary = metrics.get_metrics_summary()
        
        assert "total_executions" in summary
        assert "success_rate" in summary
        assert "average_execution_time" in summary
        assert summary["total_retry_attempts"] == 1


class TestWorkflowGraph:
    """Test WorkflowGraph functionality."""
    
    def test_initialization(self):
        """Test workflow graph initialization."""
        graph = WorkflowGraph("test-pipeline")
        assert graph.pipeline_id == "test-pipeline"
        assert len(graph.stages) == 0
        assert graph.state == StageState.PENDING
    
    def test_add_stage(self):
        """Test adding stages to workflow."""
        graph = WorkflowGraph("test-pipeline")
        
        def test_func(context):
            return "test_result"
        
        graph.add_stage("stage1", "Test Stage", test_func)
        
        assert "stage1" in graph.stages
        assert graph.stages["stage1"].name == "Test Stage"
        assert graph.stages["stage1"].func == test_func
    
    def test_add_stage_with_dependencies(self):
        """Test adding stages with dependencies."""
        graph = WorkflowGraph("test-pipeline")
        
        def func1(context):
            return "result1"
        
        def func2(context):
            return "result2"
        
        graph.add_stage("stage1", "Stage 1", func1)
        graph.add_stage("stage2", "Stage 2", func2, dependencies=["stage1"])
        
        # Stage 2 should depend on stage 1
        assert "stage1" in graph.stages["stage2"].dependencies
    
    def test_get_executable_stages(self):
        """Test getting executable stages."""
        graph = WorkflowGraph("test-pipeline")
        
        def func1(context):
            return "result1"
        
        def func2(context):
            return "result2"
        
        # Add independent stages
        graph.add_stage("stage1", "Stage 1", func1)
        graph.add_stage("stage2", "Stage 2", func2)
        
        executable = graph.get_executable_stages()
        assert "stage1" in executable
        assert "stage2" in executable
    
    def test_stage_execution(self):
        """Test stage execution."""
        graph = WorkflowGraph("test-pipeline")
        
        def test_func(context):
            return {"result": "test_value", "context": context}
        
        graph.add_stage("stage1", "Test Stage", test_func)
        
        result = graph.stages["stage1"].execute({"test": "context"})
        
        assert result["status"] == "success"
        assert result["result"]["result"] == "test_value"
        assert result["result"]["context"]["test"] == "context"
        assert graph.stages["stage1"].state == StageState.SUCCESS
    
    def test_stage_execution_with_error(self):
        """Test stage execution with error."""
        graph = WorkflowGraph("test-pipeline")
        
        def failing_func(context):
            raise Exception("Test error")
        
        graph.add_stage("stage1", "Failing Stage", failing_func)
        
        result = graph.stages["stage1"].execute({"test": "context"})
        
        assert result["status"] == "failure"
        assert "error" in result
        assert "Test error" in result["error"]
        assert graph.stages["stage1"].state == StageState.FAILURE
    
    def test_workflow_summary(self):
        """Test getting workflow summary."""
        graph = WorkflowGraph("test-pipeline")
        
        def func1(context):
            return "result1"
        
        graph.add_stage("stage1", "Stage 1", func1)
        
        summary = graph.get_workflow_summary()
        
        assert summary["pipeline_id"] == "test-pipeline"
        assert summary["total_stages"] == 1
        assert summary["completed_stages"] == 0
        assert "stage_details" in summary


class TestErrorHandler:
    """Test ErrorHandler functionality."""
    
    @pytest.mark.asyncio
    async def test_handle_error(self):
        """Test error handling."""
        handler = ErrorHandler()
        
        error_context = ErrorContext(
            pipeline_id="test-pipeline",
            stage_id="stage1",
            stage_name="Test Stage",
            error=Exception("Test error"),
            error_type="Exception"
        )
        
        stage_state = {"status": "error"}
        
        result = await handler.handle_error(error_context, stage_state)
        
        assert "strategy" in result
        assert "action" in result
        assert "should_retry" in result
    
    def test_error_statistics(self):
        """Test error statistics tracking."""
        handler = ErrorHandler()
        
        # Simulate some errors
        for i in range(3):
            error_context = ErrorContext(
                pipeline_id="test-pipeline",
                stage_id="stage1",
                stage_name="Test Stage",
                error=Exception(f"Error {i}"),
                error_type="Exception"
            )
            # We can't await here, but we can test statistics directly
            handler._update_error_statistics(error_context)
        
        stats = handler.get_error_statistics()
        
        assert stats["total_errors"] == 3
        assert "stage1:Exception" in stats["error_counts"]
        assert stats["error_counts"]["stage1:Exception"] == 3


class TestSharedMemory:
    """Test SharedMemory functionality."""
    
    @pytest.mark.asyncio
    async def test_update_run_status(self):
        """Test updating run status."""
        memory = SharedMemory()
        
        await memory.update_run_status("run123", {
            "status": "running",
            "stage": "test-stage"
        })
        
        status = await memory.get_run_status("run123")
        assert status["status"] == "running"
        assert status["stage"] == "test-stage"
        assert "updated_at" in status
    
    @pytest.mark.asyncio
    async def test_get_nonexistent_run_status(self):
        """Test getting non-existent run status."""
        memory = SharedMemory()
        
        status = await memory.get_run_status("nonexistent")
        assert status is None
    
    @pytest.mark.asyncio
    async def test_delete_run_status(self):
        """Test deleting run status."""
        memory = SharedMemory()
        
        await memory.update_run_status("run123", {"status": "running"})
        
        deleted = await memory.delete_run_status("run123")
        assert deleted is True
        
        status = await memory.get_run_status("run123")
        assert status is None
        
        # Try deleting non-existent run
        deleted = await memory.delete_run_status("nonexistent")
        assert deleted is False
    
    def test_get_all_run_statuses(self):
        """Test getting all run statuses."""
        memory = SharedMemory()
        
        # Synchronous test - we need to add data directly
        memory.run_status_store["run1"] = {"status": "completed"}
        memory.run_status_store["run2"] = {"status": "failed"}
        
        all_statuses = memory.get_all_run_statuses()
        assert len(all_statuses) == 2
        assert "run1" in all_statuses
        assert "run2" in all_statuses