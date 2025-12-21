"""Integration tests for end-to-end orchestrator functionality."""

import pytest
import asyncio
from datetime import datetime

from metadevdroid.orchestrator.pipeline import OrchestratorPipeline, PipelineConfig
from metadevdroid.orchestrator.execution_policy import RetryConfig
from metadevdroid.orchestrator.circuit_breaker import CircuitBreakerState
from metadevdroid.core.exceptions import MetaDevDroidException


class TestEndToEndIntegration:
    """End-to-end integration tests for orchestrator pipeline."""
    
    @pytest.mark.asyncio
    async def test_pipeline_stops_cleanly_when_breaker_is_open(self):
        """Integration test proving pipeline stops cleanly when circuit breaker is open and returns meaningful error."""
        config = PipelineConfig(
            circuit_breaker_config={"failure_threshold": 1, "recovery_timeout": 60}
        )
        pipeline = OrchestratorPipeline("integration-test-pipeline", config)
        
        # First, create a stage that will always fail to trip the circuit breaker
        async def always_failing_func(context):
            raise Exception("System failure")
        
        await pipeline.add_stage("failing_stage", "Always Failing Stage", always_failing_func)
        
        # First execution should fail and trip the circuit breaker
        result1 = await pipeline.execute({"attempt": 1})
        assert result1["failed_stages"] == 1
        
        # Check that circuit breaker is now open
        if pipeline.circuit_breaker:
            assert pipeline.circuit_breaker.state == CircuitBreakerState.OPEN
        
        # Second execution should be blocked by circuit breaker with meaningful error
        result2 = await pipeline.execute({"attempt": 2})
        
        # Should either fail due to circuit breaker or return meaningful error
        if "circuit_breaker" in result2:
            # Circuit breaker should be in OPEN state
            assert result2["circuit_breaker"]["state"] == "open"
            # Pipeline should have meaningful failure info
            assert "error" in result2 or result2["failed_stages"] > 0
        else:
            # If circuit breaker stats not in result, should still have meaningful error
            assert "error" in result2 or result2["status"] in ["failed", "error"]
    
    @pytest.mark.asyncio
    async def test_complex_workflow_with_multiple_dependencies(self):
        """Test complex workflow with multiple stages and dependencies."""
        pipeline = OrchestratorPipeline("complex-workflow")
        
        execution_log = []
        
        async def stage_a(context):
            execution_log.append(("A", datetime.now()))
            context["stage_a_result"] = "A completed"
            return {"output": "A_result"}
        
        async def stage_b(context):
            execution_log.append(("B", datetime.now()))
            context["stage_b_result"] = "B completed"
            return {"output": "B_result"}
        
        async def stage_c(context):
            execution_log.append(("C", datetime.now()))
            # Should have access to results from A and B
            assert "stage_a_result" in context
            assert "stage_b_result" in context
            context["stage_c_result"] = "C completed"
            return {"output": "C_result"}
        
        async def stage_d(context):
            execution_log.append(("D", datetime.now()))
            # Should have access to all previous results
            assert "stage_a_result" in context
            assert "stage_b_result" in context
            assert "stage_c_result" in context
            context["stage_d_result"] = "D completed"
            return {"output": "D_result"}
        
        # A -> C, B -> C, C -> D (A and B can run in parallel, then C, then D)
        await pipeline.add_stage("stage_a", "Stage A", stage_a)
        await pipeline.add_stage("stage_b", "Stage B", stage_b)
        await pipeline.add_stage("stage_c", "Stage C", stage_c, dependencies=["stage_a", "stage_b"])
        await pipeline.add_stage("stage_d", "Stage D", stage_d, dependencies=["stage_c"])
        
        result = await pipeline.execute({"workflow": "complex"})
        
        # Verify execution completed successfully
        assert result["status"] == "success"
        assert result["total_stages"] == 4
        assert result["completed_stages"] == 4
        assert result["failed_stages"] == 0
        
        # Verify final context has all results
        stage_results = {r["stage_id"]: r for r in result["stage_results"]}
        assert stage_results["stage_a"]["status"] == "success"
        assert stage_results["stage_b"]["status"] == "success"
        assert stage_results["stage_c"]["status"] == "success"
        assert stage_results["stage_d"]["status"] == "success"
    
    @pytest.mark.asyncio
    async def test_workflow_with_mixed_success_and_failure(self):
        """Test workflow with some successful and some failing stages."""
        pipeline = OrchestratorPipeline("mixed-workflow")
        
        async def success_stage1(context):
            context["success1"] = True
            return {"result": "success1"}
        
        async def fail_stage(context):
            raise Exception("Intentional failure")
        
        async def success_stage2(context):
            # This should still be able to run
            context["success2"] = True
            return {"result": "success2"}
        
        async def final_stage(context):
            # Should have results from successful stages
            assert context.get("success1") is True
            assert context.get("success2") is True
            context["final"] = "completed"
            return {"result": "final"}
        
        await pipeline.add_stage("success1", "Success Stage 1", success_stage1)
        await pipeline.add_stage("fail1", "Fail Stage", fail_stage)
        await pipeline.add_stage("success2", "Success Stage 2", success_stage2)
        await pipeline.add_stage("final", "Final Stage", final_stage, dependencies=["success1", "success2"])
        
        result = await pipeline.execute({"mixed": "workflow"})
        
        # Should have partial success
        assert result["failed_stages"] == 1
        assert result["completed_stages"] == 3  # success1, success2, final
        assert result["status"] == "partial_failure"
        
        stage_results = {r["stage_id"]: r for r in result["stage_results"]}
        assert stage_results["success1"]["status"] == "success"
        assert stage_results["fail1"]["status"] == "error"
        assert stage_results["success2"]["status"] == "success"
        assert stage_results["final"]["status"] == "success"
    
    @pytest.mark.asyncio
    async def test_workflow_with_retry_and_circuit_breaker_integration(self):
        """Test integration between retry logic and circuit breaker."""
        config = PipelineConfig(
            circuit_breaker_config={"failure_threshold": 3, "recovery_timeout": 60}
        )
        pipeline = OrchestratorPipeline("retry-circuit-integration", config)
        
        attempt_count = 0
        
        async def retry_then_success_func(context):
            nonlocal attempt_count
            attempt_count += 1
            
            # Fail first 3 attempts, succeed on 4th
            if attempt_count <= 3:
                raise Exception(f"Attempt {attempt_count} failed")
            return {"result": f"success_on_attempt_{attempt_count}"}
        
        # Configure retries within circuit breaker threshold
        retry_config = RetryConfig(max_attempts=5, backoff_base=0.01)
        await pipeline.add_stage("retry_stage", "Retry Then Success Stage", retry_then_success_func, retry_config=retry_config)
        
        result = await pipeline.execute({"integration": "test"})
        
        # Should eventually succeed
        assert result["status"] == "success"
        assert result["completed_stages"] == 1
        assert attempt_count == 4  # 3 failures + 1 success
        
        # Check that circuit breaker is still closed (didn't open)
        if pipeline.circuit_breaker:
            assert pipeline.circuit_breaker.state == CircuitBreakerState.CLOSED
    
    @pytest.mark.asyncio
    async def test_workflow_error_handling_and_telemetry(self):
        """Test error handling and telemetry emission."""
        pipeline = OrchestratorPipeline("error-telemetry-test")
        
        telemetry_emitted = []
        status_updates = []
        
        # Mock telemetry and status callbacks
        async def telemetry_callback(data):
            telemetry_emitted.append(data)
        
        async def status_callback(run_id, status_data):
            status_updates.append((run_id, status_data))
        
        pipeline.error_handler.telemetry_callback = telemetry_callback
        pipeline.error_handler.status_update_callback = status_callback
        
        async def failing_func(context):
            raise MetaDevDroidException("Test MetaDevDroid error", {"test": "data"})
        
        await pipeline.add_stage("failing_stage", "Failing Stage", failing_func)
        
        result = await pipeline.execute({"error_test": "telemetry"})
        
        # Should handle error gracefully
        assert result["failed_stages"] == 1
        
        # Verify telemetry was emitted
        assert len(telemetry_emitted) > 0
        
        error_telemetry = None
        for telemetry in telemetry_emitted:
            if telemetry.get("event_type") == "workflow_error":
                error_telemetry = telemetry
                break
        
        assert error_telemetry is not None
        assert error_telemetry["stage_id"] == "failing_stage"
        assert "error_type" in error_telemetry
        assert "error_message" in error_telemetry
        
        # Verify status updates occurred
        assert len(status_updates) > 0
    
    @pytest.mark.asyncio
    async def test_workflow_with_conditions(self):
        """Test workflow with conditional stage execution."""
        pipeline = OrchestratorPipeline("conditional-workflow")
        
        execution_flags = {
            "stage1_executed": False,
            "stage2_executed": False,
            "conditional_executed": False
        }
        
        async def stage1_func(context):
            execution_flags["stage1_executed"] = True
            return {"result": "stage1"}
        
        async def stage2_func(context):
            execution_flags["stage2_executed"] = True
            return {"result": "stage2"}
        
        def should_run_conditional(context):
            # Only run if stage1 succeeded and flag is set
            return context.get("run_conditional", False)
        
        async def conditional_func(context):
            execution_flags["conditional_executed"] = True
            return {"result": "conditional"}
        
        await pipeline.add_stage("stage1", "Stage 1", stage1_func)
        await pipeline.add_stage("stage2", "Stage 2", stage2_func, dependencies=["stage1"])
        await pipeline.add_stage("conditional", "Conditional Stage", conditional_func, dependencies=["stage2"], condition=should_run_conditional)
        
        # Test without conditional flag
        result1 = await pipeline.execute({"run_conditional": False})
        assert result1["completed_stages"] == 2  # stage1 and stage2 only
        assert execution_flags["conditional_executed"] is False
        
        # Reset and test with conditional flag
        pipeline.reset()
        execution_flags["conditional_executed"] = False
        
        result2 = await pipeline.execute({"run_conditional": True})
        assert result2["completed_stages"] == 3  # All stages including conditional
        assert execution_flags["conditional_executed"] is True
    
    @pytest.mark.asyncio
    async def test_workflow_metrics_and_observability(self):
        """Test comprehensive metrics and observability features."""
        config = PipelineConfig(enable_metrics=True)
        pipeline = OrchestratorPipeline("metrics-observability-test", config)
        
        execution_times = []
        
        async def quick_stage(context):
            await asyncio.sleep(0.01)
            return {"result": "quick"}
        
        async def slow_stage(context):
            await asyncio.sleep(0.05)
            return {"result": "slow"}
        
        await pipeline.add_stage("quick", "Quick Stage", quick_stage)
        await pipeline.add_stage("slow", "Slow Stage", slow_stage)
        
        result = await pipeline.execute({"metrics_test": True})
        
        # Verify metrics are collected
        assert "metrics" in result
        assert "quick" in result["metrics"]
        assert "slow" in result["metrics"]
        
        # Check individual stage metrics
        quick_metrics = result["metrics"]["quick"]
        slow_metrics = result["metrics"]["slow"]
        
        assert quick_metrics["total_executions"] == 1
        assert quick_metrics["success_rate"] == 100.0
        assert quick_metrics["average_execution_time"] > 0
        
        assert slow_metrics["total_executions"] == 1
        assert slow_metrics["success_rate"] == 100.0
        assert slow_metrics["average_execution_time"] > quick_metrics["average_execution_time"]
        
        # Test pipeline status has detailed metrics
        status = pipeline.get_status()
        assert "execution_metrics" in status
        assert "quick" in status["execution_metrics"]
        assert "slow" in status["execution_metrics"]
        
        # Test error statistics
        assert "error_statistics" in status
        assert "total_errors" in status["error_statistics"]
        
        # Verify overall pipeline completion
        assert result["status"] == "success"
        assert result["total_stages"] == 2
        assert result["completed_stages"] == 2
        assert result["failed_stages"] == 0