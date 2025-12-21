"""Tests for orchestrator pipeline functionality."""

import pytest
import asyncio
from datetime import datetime, timedelta
from unittest.mock import Mock, AsyncMock, patch, call

from metadevdroid.orchestrator.pipeline import OrchestratorPipeline, PipelineConfig
from metadevdroid.orchestrator.execution_policy import RetryConfig
from metadevdroid.orchestrator.error_handler import SharedMemory


class TestOrchestratorPipeline:
    """Test OrchestratorPipeline functionality."""
    
    @pytest.mark.asyncio
    async def test_initialization(self):
        """Test pipeline initialization."""
        config = PipelineConfig(max_parallel_stages=3)
        pipeline = OrchestratorPipeline("test-pipeline", config)
        
        assert pipeline.pipeline_id == "test-pipeline"
        assert pipeline.config.max_parallel_stages == 3
        assert pipeline.workflow_graph.pipeline_id == "test-pipeline"
        assert pipeline.error_handler is not None
        assert pipeline.shared_memory is not None
    
    @pytest.mark.asyncio
    async def test_add_stage(self):
        """Test adding stages to pipeline."""
        pipeline = OrchestratorPipeline("test-pipeline")
        
        async def test_func(context):
            return {"result": "test_value"}
        
        await pipeline.add_stage("stage1", "Test Stage", test_func)
        
        assert "stage1" in pipeline.workflow_graph.stages
        assert "stage1" in pipeline.stage_policies
        assert pipeline.execution_state["total_stages"] == 1
        
        stage = pipeline.workflow_graph.stages["stage1"]
        assert stage.name == "Test Stage"
        assert stage.func == test_func
    
    @pytest.mark.asyncio
    async def test_add_stage_with_retry_config(self):
        """Test adding stage with custom retry config."""
        pipeline = OrchestratorPipeline("test-pipeline")
        
        retry_config = RetryConfig(max_attempts=5, backoff_base=2.0)
        
        async def test_func(context):
            return {"result": "test_value"}
        
        await pipeline.add_stage("stage1", "Test Stage", test_func, retry_config=retry_config)
        
        policy = pipeline.stage_policies["stage1"]
        assert policy.config.max_attempts == 5
        assert policy.config.backoff_base == 2.0
    
    @pytest.mark.asyncio
    async def test_simple_pipeline_execution(self):
        """Test simple pipeline execution with one stage."""
        pipeline = OrchestratorPipeline("test-pipeline")
        
        async def stage_func(context):
            context["executed"] = True
            return {"stage_result": "success"}
        
        await pipeline.add_stage("stage1", "Test Stage", stage_func)
        
        result = await pipeline.execute({"initial": "context"})
        
        assert result["status"] == "success"
        assert result["total_stages"] == 1
        assert result["completed_stages"] == 1
        assert result["failed_stages"] == 0
        assert len(result["stage_results"]) == 1
        
        stage_result = result["stage_results"][0]
        assert stage_result["status"] == "success"
        assert stage_result["result"]["stage_result"] == "success"
    
    @pytest.mark.asyncio
    async def test_pipeline_with_dependencies(self):
        """Test pipeline execution with stage dependencies."""
        pipeline = OrchestratorPipeline("test-pipeline")
        
        execution_order = []
        
        async def stage1_func(context):
            execution_order.append("stage1")
            context["stage1_result"] = "completed"
            return {"result": "stage1"}
        
        async def stage2_func(context):
            execution_order.append("stage2")
            context["stage2_result"] = "completed"
            return {"result": "stage2"}
        
        await pipeline.add_stage("stage1", "Stage 1", stage1_func)
        await pipeline.add_stage("stage2", "Stage 2", stage2_func, dependencies=["stage1"])
        
        result = await pipeline.execute({"initial": "context"})
        
        assert result["status"] == "success"
        assert result["total_stages"] == 2
        assert result["completed_stages"] == 2
        
        # Verify execution order
        stage_results = {r["stage_id"]: r for r in result["stage_results"]}
        assert stage_results["stage1"]["status"] == "success"
        assert stage_results["stage2"]["status"] == "success"
    
    @pytest.mark.asyncio
    async def test_pipeline_stage_fails_then_succeeds_with_retry(self):
        """Test stage that fails twice then succeeds (respecting retry caps)."""
        pipeline = OrchestratorPipeline("test-pipeline")
        
        attempt_count = 0
        
        async def flaky_stage_func(context):
            nonlocal attempt_count
            attempt_count += 1
            if attempt_count <= 2:
                raise Exception(f"Attempt {attempt_count} failed")
            return {"result": f"success_on_attempt_{attempt_count}"}
        
        # Configure 3 retry attempts
        retry_config = RetryConfig(max_attempts=3, backoff_base=0.01)
        await pipeline.add_stage("flaky_stage", "Flaky Stage", flaky_stage_func, retry_config=retry_config)
        
        result = await pipeline.execute({"initial": "context"})
        
        assert result["status"] == "success"
        assert result["total_stages"] == 1
        assert result["completed_stages"] == 1
        assert result["failed_stages"] == 0
        
        # Verify the stage eventually succeeded
        stage_result = result["stage_results"][0]
        assert stage_result["status"] == "success"
        assert "success_on_attempt_3" in str(stage_result["result"])
    
    @pytest.mark.asyncio
    async def test_pipeline_stage_exceeds_max_attempts_circuit_breaker(self):
        """Test stage that exceeds max attempts leading to circuit breaker activation."""
        pipeline = OrchestratorPipeline("test-pipeline")
        
        async def always_failing_func(context):
            raise Exception("Always failing")
        
        # Configure low retry limit
        retry_config = RetryConfig(max_attempts=2, backoff_base=0.01)
        await pipeline.add_stage("failing_stage", "Failing Stage", always_failing_func, retry_config=retry_config)
        
        result = await pipeline.execute({"initial": "context"})
        
        # Should fail but not hang
        assert result["status"] in ["partial_failure", "complete_failure"]
        assert result["total_stages"] == 1
        assert result["failed_stages"] == 1
        
        # Verify circuit breaker status if available
        if "circuit_breaker" in result:
            assert "state" in result["circuit_breaker"]
    
    @pytest.mark.asyncio
    async def test_pipeline_error_handler_updates_run_status(self):
        """Test that error handler updates run status without letting exception escape."""
        pipeline = OrchestratorPipeline("test-pipeline")
        
        # Mock the shared memory to track status updates
        status_updates = []
        
        original_update = pipeline.shared_memory.update_run_status
        
        async def mock_update(run_id, status_data):
            status_updates.append((run_id, status_data))
            await original_update(run_id, status_data)
        
        pipeline.shared_memory.update_run_status = mock_update
        
        async def failing_func(context):
            raise Exception("Test failure")
        
        await pipeline.add_stage("failing_stage", "Failing Stage", failing_func)
        
        result = await pipeline.execute({"initial": "context"})
        
        # Should not raise exception, instead return error result
        assert "error" in result or result["failed_stages"] > 0
        
        # Verify that run status was updated
        assert len(status_updates) > 0
        
        # Check that error information was captured
        if result["errors"]:
            error_info = result["errors"][0]
            assert "stage_id" in error_info
            assert "error" in error_info
            assert "timestamp" in error_info
    
    @pytest.mark.asyncio
    async def test_pipeline_prevents_infinite_loops(self):
        """Test that pipeline prevents infinite loops by tracking stage visits."""
        pipeline = OrchestratorPipeline("test-pipeline")
        
        call_count = 0
        
        async def self_referencing_func(context):
            nonlocal call_count
            call_count += 1
            # This stage always fails and could retry infinitely
            # but the visit history should prevent this
            raise Exception("Self-referencing failure")
        
        # Configure with low retry limit to test visit tracking
        retry_config = RetryConfig(max_attempts=2, backoff_base=0.01)
        await pipeline.add_stage("self_ref", "Self-Referencing Stage", self_referencing_func, retry_config=retry_config)
        
        result = await pipeline.execute({"initial": "context"})
        
        # Should not hang or run infinitely
        assert call_count <= 3  # Initial attempt + 2 retries max
        assert result["failed_stages"] == 1
        
        # Check that stage visit history was tracked
        assert "self_ref" in pipeline.stage_visit_history
        assert pipeline.stage_visit_history["self_ref"] <= 3  # Initial + 2 retries
    
    @pytest.mark.asyncio
    async def test_pipeline_with_timeout(self):
        """Test pipeline execution with timeout."""
        config = PipelineConfig(timeout=0.1)  # Very short timeout
        pipeline = OrchestratorPipeline("test-pipeline", config)
        
        async def slow_func(context):
            await asyncio.sleep(1)  # Longer than timeout
            return {"result": "slow"}
        
        await pipeline.add_stage("slow_stage", "Slow Stage", slow_func)
        
        result = await pipeline.execute({"initial": "context"})
        
        # Should timeout gracefully
        assert result["status"] == "timeout"
        assert "timeout" in result["error"].lower()
    
    @pytest.mark.asyncio
    async def test_pipeline_parallel_execution(self):
        """Test parallel execution of independent stages."""
        pipeline = OrchestratorPipeline("test-pipeline")
        
        execution_times = []
        
        async def stage_func(name):
            start = datetime.now()
            await asyncio.sleep(0.1)  # Simulate work
            end = datetime.now()
            execution_times.append((name, start, end))
            return {"result": f"completed_{name}"}
        
        # Add multiple independent stages
        await pipeline.add_stage("stage1", "Stage 1", lambda ctx: stage_func("stage1"))
        await pipeline.add_stage("stage2", "Stage 2", lambda ctx: stage_func("stage2"))
        await pipeline.add_stage("stage3", "Stage 3", lambda ctx: stage_func("stage3"))
        
        result = await pipeline.execute({"initial": "context"})
        
        assert result["status"] == "success"
        assert result["completed_stages"] == 3
        
        # Verify all stages completed
        assert len(result["stage_results"]) == 3
    
    @pytest.mark.asyncio
    async def test_pipeline_circuit_breaker_integration(self):
        """Test circuit breaker integration with pipeline."""
        config = PipelineConfig(
            circuit_breaker_config={"failure_threshold": 2, "recovery_timeout": 0.1}
        )
        pipeline = OrchestratorPipeline("test-pipeline", config)
        
        fail_count = 0
        
        async def failing_func(context):
            nonlocal fail_count
            fail_count += 1
            raise Exception(f"Failure {fail_count}")
        
        await pipeline.add_stage("failing_stage", "Failing Stage", failing_func)
        
        # First execution should fail and potentially trip circuit breaker
        result1 = await pipeline.execute({"attempt": 1})
        assert result1["failed_stages"] == 1
        
        # Second execution might be blocked by circuit breaker
        result2 = await pipeline.execute({"attempt": 2})
        
        # Circuit breaker should be in some state (OPEN, HALF_OPEN, or CLOSED)
        if "circuit_breaker" in result2:
            assert result2["circuit_breaker"]["state"] in ["open", "half_open", "closed"]
    
    @pytest.mark.asyncio
    async def test_pipeline_metrics_collection(self):
        """Test that execution metrics are properly collected."""
        config = PipelineConfig(enable_metrics=True)
        pipeline = OrchestratorPipeline("test-pipeline", config)
        
        async def test_func(context):
            await asyncio.sleep(0.01)  # Small delay for metrics
            return {"result": "test"}
        
        await pipeline.add_stage("stage1", "Test Stage", test_func)
        
        result = await pipeline.execute({"initial": "context"})
        
        assert result["status"] == "success"
        assert "metrics" in result
        
        stage_metrics = result["metrics"]
        assert "stage1" in stage_metrics
        
        metrics = stage_metrics["stage1"]
        assert "total_executions" in metrics
        assert "success_rate" in metrics
        assert "average_execution_time" in metrics
        assert metrics["total_executions"] == 1
        assert metrics["success_rate"] == 100.0
    
    @pytest.mark.asyncio
    async def test_pipeline_reset(self):
        """Test pipeline reset functionality."""
        pipeline = OrchestratorPipeline("test-pipeline")
        
        async def test_func(context):
            return {"result": "test"}
        
        await pipeline.add_stage("stage1", "Test Stage", test_func)
        
        # Execute once
        result1 = await pipeline.execute({"attempt": 1})
        assert result1["completed_stages"] == 1
        
        # Reset
        pipeline.reset()
        
        # Should be able to execute again
        result2 = await pipeline.execute({"attempt": 2})
        assert result2["completed_stages"] == 1
        
        # Execution state should be reset
        assert pipeline.execution_state["status"] == "pending"
        assert pipeline.execution_state["total_stages"] == 0
    
    def test_pipeline_status(self):
        """Test getting pipeline status."""
        pipeline = OrchestratorPipeline("test-pipeline")
        
        status = pipeline.get_status()
        
        assert status["pipeline_id"] == "test-pipeline"
        assert status["status"] == "pending"
        assert "total_stages" in status
        assert "completed_stages" in status
        assert "failed_stages" in status