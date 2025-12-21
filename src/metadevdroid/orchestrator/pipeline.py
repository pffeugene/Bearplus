"""Main orchestrator pipeline that coordinates workflow execution with error handling and retry policies."""

from typing import Dict, Any, Optional, List, Callable, Union
from datetime import datetime
import asyncio
import uuid

from metadevdroid.core.logging import get_logger
from metadevdroid.core.exceptions import MetaDevDroidException
from metadevdroid.orchestrator.workflow_graph import WorkflowGraph, WorkflowStage, StageState
from metadevdroid.orchestrator.circuit_breaker import CircuitBreaker, CircuitBreakerState
from metadevdroid.orchestrator.execution_policy import ExecutionPolicy, RetryConfig, ExecutionMetrics
from metadevdroid.orchestrator.error_handler import ErrorHandler, ErrorContext, SharedMemory

logger = get_logger(__name__)


class PipelineConfig:
    """Configuration for orchestrator pipeline."""
    
    def __init__(
        self,
        max_parallel_stages: int = 5,
        default_retry_config: Optional[RetryConfig] = None,
        circuit_breaker_config: Optional[Dict[str, Any]] = None,
        enable_circuit_breaker: bool = True,
        enable_metrics: bool = True,
        timeout: Optional[float] = None
    ):
        """Initialize pipeline configuration.
        
        Args:
            max_parallel_stages: Maximum number of stages to run in parallel
            default_retry_config: Default retry configuration for stages
            circuit_breaker_config: Circuit breaker configuration
            enable_circuit_breaker: Whether to enable circuit breaker
            enable_metrics: Whether to collect execution metrics
            timeout: Overall pipeline timeout in seconds
        """
        self.max_parallel_stages = max_parallel_stages
        self.default_retry_config = default_retry_config or RetryConfig()
        self.circuit_breaker_config = circuit_breaker_config or {}
        self.enable_circuit_breaker = enable_circuit_breaker
        self.enable_metrics = enable_metrics
        self.timeout = timeout


class OrchestratorPipeline:
    """Orchestrator pipeline that manages workflow execution with robust error handling."""
    
    def __init__(
        self,
        pipeline_id: str,
        config: Optional[PipelineConfig] = None
    ):
        """Initialize orchestrator pipeline.
        
        Args:
            pipeline_id: Unique identifier for the pipeline
            config: Pipeline configuration
        """
        self.pipeline_id = pipeline_id
        self.config = config or PipelineConfig()
        
        # Initialize components
        self.workflow_graph = WorkflowGraph(pipeline_id)
        self.error_handler = ErrorHandler()
        self.shared_memory = SharedMemory()
        
        # Circuit breaker
        self.circuit_breaker = None
        if self.config.enable_circuit_breaker:
            breaker_config = {
                "name": f"pipeline_{pipeline_id}",
                **self.config.circuit_breaker_config
            }
            self.circuit_breaker = CircuitBreaker(**breaker_config)
        
        # Execution tracking
        self.execution_state = {
            "status": "pending",
            "started_at": None,
            "completed_at": None,
            "total_stages": 0,
            "completed_stages": 0,
            "failed_stages": 0,
            "current_stage": None,
            "stage_results": {},
            "errors": [],
            "metrics": {}
        }
        
        # Stage management
        self.stage_policies: Dict[str, ExecutionPolicy] = {}
        self.stage_metrics: Dict[str, ExecutionMetrics] = {}
        self.stage_visit_history: Dict[str, int] = {}  # Track visited stages to prevent infinite loops
        
        logger.info(f"OrchestratorPipeline initialized: {pipeline_id}")
    
    async def execute(
        self,
        initial_context: Dict[str, Any],
        stages: Optional[List[Dict[str, Any]]] = None
    ) -> Dict[str, Any]:
        """Execute the pipeline with the provided stages and context.
        
        Args:
            initial_context: Initial execution context
            stages: List of stage definitions (optional, can be added via add_stage)
            
        Returns:
            Execution result
        """
        execution_id = str(uuid.uuid4())
        self.execution_state["execution_id"] = execution_id
        self.execution_state["started_at"] = datetime.now()
        self.execution_state["status"] = "running"
        
        logger.info(f"Starting pipeline execution: {self.pipeline_id} (ID: {execution_id})")
        
        try:
            # Add stages if provided
            if stages:
                await self._add_stages_from_config(stages)
            
            # Check circuit breaker before starting
            if self.circuit_breaker and self.circuit_breaker.state == CircuitBreakerState.OPEN:
                raise RuntimeError(
                    f"Pipeline {self.pipeline_id} circuit breaker is OPEN. "
                    "Pipeline execution blocked."
                )
            
            # Update initial run status
            await self.shared_memory.update_run_status(
                execution_id,
                {
                    "pipeline_id": self.pipeline_id,
                    "status": "running",
                    "started_at": self.execution_state["started_at"].isoformat(),
                    "execution_id": execution_id
                }
            )
            
            # Execute pipeline with timeout
            if self.config.timeout:
                result = await asyncio.wait_for(
                    self._execute_workflow(initial_context),
                    timeout=self.config.timeout
                )
            else:
                result = await self._execute_workflow(initial_context)
            
            # Mark as completed
            self.execution_state["completed_at"] = datetime.now()
            self.execution_state["status"] = "completed"
            
            logger.info(f"Pipeline execution completed: {self.pipeline_id}")
            return result
            
        except asyncio.TimeoutError:
            self.execution_state["completed_at"] = datetime.now()
            self.execution_state["status"] = "timeout"
            error_msg = f"Pipeline {self.pipeline_id} timed out after {self.config.timeout}s"
            logger.error(error_msg)
            
            await self._handle_pipeline_error(
                RuntimeError(error_msg),
                initial_context
            )
            
            return self._create_error_result(error_msg)
            
        except Exception as e:
            self.execution_state["completed_at"] = datetime.now()
            self.execution_state["status"] = "failed"
            
            logger.error(f"Pipeline execution failed: {self.pipeline_id} - {e}")
            await self._handle_pipeline_error(e, initial_context)
            
            return self._create_error_result(str(e))
        
        finally:
            # Update final run status
            await self.shared_memory.update_run_status(
                execution_id,
                {
                    "status": self.execution_state["status"],
                    "completed_at": self.execution_state["completed_at"].isoformat(),
                    "execution_state": self.execution_state.copy()
                }
            )
    
    async def add_stage(
        self,
        stage_id: str,
        name: str,
        func: Callable,
        on_error: Optional[Callable] = None,
        dependencies: Optional[List[str]] = None,
        condition: Optional[Callable] = None,
        retry_config: Optional[RetryConfig] = None
    ) -> None:
        """Add a stage to the pipeline.
        
        Args:
            stage_id: Unique identifier for the stage
            name: Human-readable name
            func: Function to execute for this stage
            on_error: Error handler function
            dependencies: List of stage IDs this stage depends on
            condition: Optional condition function
            retry_config: Retry configuration for this stage
        """
        # Add to workflow graph
        self.workflow_graph.add_stage(
            stage_id, name, func, on_error, dependencies, condition
        )
        
        # Create execution policy
        policy_config = retry_config or self.config.default_retry_config
        self.stage_policies[stage_id] = ExecutionPolicy(policy_config)
        
        # Create metrics tracker
        if self.config.enable_metrics:
            self.stage_metrics[stage_id] = ExecutionMetrics()
        
        # Reset visit history for new stage
        self.stage_visit_history[stage_id] = 0
        
        self.execution_state["total_stages"] += 1
        
        logger.info(f"Added stage to pipeline: {name} ({stage_id})")
    
    async def _execute_workflow(self, context: Dict[str, Any]) -> Dict[str, Any]:
        """Execute the workflow with error handling and retry logic.
        
        Args:
            context: Execution context
            
        Returns:
            Execution result
        """
        workflow_results = []
        failed_stages = []
        
        while not self.workflow_graph.is_complete():
            # Get executable stages
            executable_stages = self.workflow_graph.get_executable_stages()
            
            if not executable_stages:
                # No more stages can be executed
                break
            
            # Limit parallel execution
            stages_to_execute = executable_stages[:self.config.max_parallel_stages]
            
            # Execute stages (potentially in parallel)
            stage_tasks = []
            for stage_id in stages_to_execute:
                task = asyncio.create_task(
                    self._execute_stage(stage_id, context)
                )
                stage_tasks.append((stage_id, task))
            
            # Wait for completion
            for stage_id, task in stage_tasks:
                try:
                    result = await task
                    workflow_results.append(result)
                    
                    # Update workflow state
                    success = result.get("status") == "success"
                    self.workflow_graph.mark_stage_completed(stage_id, success)
                    
                    if not success:
                        failed_stages.append(stage_id)
                    
                    # Update counters
                    self.execution_state["completed_stages"] += 1
                    
                except Exception as e:
                    logger.error(f"Stage execution task failed for {stage_id}: {e}")
                    failed_stages.append(stage_id)
                    
                    # Create error result
                    error_result = {
                        "stage_id": stage_id,
                        "status": "error",
                        "error": str(e),
                        "timestamp": datetime.now().isoformat()
                    }
                    workflow_results.append(error_result)
        
        # Determine overall result
        if failed_stages:
            self.execution_state["failed_stages"] = len(failed_stages)
            self.execution_state["status"] = "partial_failure" if workflow_results else "complete_failure"
        else:
            self.execution_state["status"] = "success"
        
        return self._create_final_result(workflow_results, failed_stages)
    
    async def _execute_stage(
        self,
        stage_id: str,
        context: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Execute a single stage with retry logic and error handling.
        
        Args:
            stage_id: Stage identifier
            context: Execution context
            
        Returns:
            Stage execution result
        """
        if stage_id not in self.workflow_graph.stages:
            raise ValueError(f"Stage {stage_id} not found in workflow")
        
        stage = self.workflow_graph.stages[stage_id]
        self.execution_state["current_stage"] = stage_id
        
        # Check visit history to prevent infinite loops
        self.stage_visit_history[stage_id] += 1
        max_visits = self.stage_policies[stage_id].config.max_attempts
        
        if self.stage_visit_history[stage_id] > max_visits:
            # Short-circuit through error handler
            error_result = await self._handle_stage_error(
                stage_id,
                RuntimeError(f"Stage {stage_id} exceeded maximum visit limit ({max_visits})"),
                context
            )
            return error_result
        
        logger.info(f"Executing stage: {stage.name} ({stage_id})")
        
        start_time = datetime.now()
        
        try:
            # Get execution policy for this stage
            policy = self.stage_policies[stage_id]
            
            # Execute with circuit breaker protection
            if self.circuit_breaker:
                result = await self.circuit_breaker.acall(
                    policy.execute_with_retry,
                    stage.execute,
                    context
                )
            else:
                result = await policy.execute_with_retry(
                    stage.execute,
                    context
                )
            
            execution_time = (datetime.now() - start_time).total_seconds()
            
            # Update metrics
            if self.config.enable_metrics and stage_id in self.stage_metrics:
                metrics = self.stage_metrics[stage_id]
                metrics.record_execution(
                    success=True,
                    execution_time=execution_time,
                    retry_attempts=policy.attempt_count - 1
                )
            
            logger.info(f"Stage completed: {stage.name} ({stage_id})")
            return result
            
        except Exception as e:
            execution_time = (datetime.now() - start_time).total_seconds()
            
            # Update metrics
            if self.config.enable_metrics and stage_id in self.stage_metrics:
                metrics = self.stage_metrics[stage_id]
                metrics.record_execution(
                    success=False,
                    execution_time=execution_time,
                    retry_attempts=policy.attempt_count - 1
                )
            
            logger.error(f"Stage failed: {stage.name} ({stage_id}) - {e}")
            
            # Handle stage error through error handler
            return await self._handle_stage_error(stage_id, e, context)
    
    async def _handle_stage_error(
        self,
        stage_id: str,
        error: Exception,
        context: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Handle errors in stage execution.
        
        Args:
            stage_id: Stage identifier
            error: The error that occurred
            context: Execution context
            
        Returns:
            Error handling result
        """
        if stage_id not in self.workflow_graph.stages:
            stage_name = stage_id
        else:
            stage_name = self.workflow_graph.stages[stage_id].name
        
        # Create error context
        policy = self.stage_policies.get(stage_id)
        retry_count = policy.attempt_count - 1 if policy else 0
        max_retries = policy.config.max_attempts if policy else 3
        
        error_context = ErrorContext(
            pipeline_id=self.pipeline_id,
            stage_id=stage_id,
            stage_name=stage_name,
            error=error,
            error_type=type(error).__name__,
            execution_metadata=context,
            retry_count=retry_count,
            max_retries=max_retries
        )
        
        # Get current stage state
        stage_state = {
            "stage_id": stage_id,
            "stage_name": stage_name,
            "status": "error",
            "retry_count": retry_count,
            "execution_context": context
        }
        
        # Handle error through error handler
        handling_result = await self.error_handler.handle_error(error_context, stage_state)
        
        # Check if circuit breaker should open
        if self.circuit_breaker and handling_result["action"] == "fail_stage":
            self.circuit_breaker._on_failure()
        
        # Add to execution errors
        self.execution_state["errors"].append({
            "stage_id": stage_id,
            "error": str(error),
            "error_type": type(error).__name__,
            "timestamp": datetime.now().isoformat(),
            "handling_strategy": handling_result["strategy"]
        })
        
        return {
            "stage_id": stage_id,
            "stage_name": stage_name,
            "status": "error",
            "error": str(error),
            "error_type": type(error).__name__,
            "handling_strategy": handling_result["strategy"],
            "retry_count": retry_count,
            "timestamp": datetime.now().isoformat()
        }
    
    async def _handle_pipeline_error(
        self,
        error: Exception,
        context: Dict[str, Any]
    ) -> None:
        """Handle pipeline-level errors.
        
        Args:
            error: The pipeline error
            context: Execution context
        """
        error_context = ErrorContext(
            pipeline_id=self.pipeline_id,
            stage_id="pipeline",
            stage_name="Pipeline",
            error=error,
            error_type=type(error).__name__,
            execution_metadata=context,
            retry_count=0,
            max_retries=0
        )
        
        stage_state = {
            "stage_id": "pipeline",
            "stage_name": "Pipeline",
            "status": "error",
            "execution_context": context
        }
        
        await self.error_handler.handle_error(error_context, stage_state)
    
    async def _add_stages_from_config(self, stages: List[Dict[str, Any]]) -> None:
        """Add stages from configuration.
        
        Args:
            stages: List of stage configurations
        """
        for stage_config in stages:
            await self.add_stage(**stage_config)
    
    def _create_final_result(
        self,
        workflow_results: List[Dict[str, Any]],
        failed_stages: List[str]
    ) -> Dict[str, Any]:
        """Create the final execution result.
        
        Args:
            workflow_results: Results from all workflow stages
            failed_stages: List of failed stage IDs
            
        Returns:
            Final execution result
        """
        duration = None
        if self.execution_state["started_at"] and self.execution_state["completed_at"]:
            duration = (
                self.execution_state["completed_at"] - self.execution_state["started_at"]
            ).total_seconds()
        
        result = {
            "pipeline_id": self.pipeline_id,
            "execution_id": self.execution_state.get("execution_id"),
            "status": self.execution_state["status"],
            "started_at": self.execution_state["started_at"].isoformat() if self.execution_state["started_at"],
            "completed_at": self.execution_state["completed_at"].isoformat() if self.execution_state["completed_at"],
            "duration": duration,
            "total_stages": self.execution_state["total_stages"],
            "completed_stages": self.execution_state["completed_stages"],
            "failed_stages": len(failed_stages),
            "stage_results": workflow_results,
            "workflow_summary": self.workflow_graph.get_workflow_summary()
        }
        
        # Add metrics if enabled
        if self.config.enable_metrics:
            result["metrics"] = {
                stage_id: metrics.get_metrics_summary()
                for stage_id, metrics in self.stage_metrics.items()
            }
        
        # Add circuit breaker status if enabled
        if self.circuit_breaker:
            result["circuit_breaker"] = self.circuit_breaker.get_stats()
        
        return result
    
    def _create_error_result(self, error_message: str) -> Dict[str, Any]:
        """Create an error result.
        
        Args:
            error_message: Error message
            
        Returns:
            Error result dictionary
        """
        return {
            "pipeline_id": self.pipeline_id,
            "execution_id": self.execution_state.get("execution_id"),
            "status": "error",
            "error": error_message,
            "started_at": self.execution_state["started_at"].isoformat() if self.execution_state["started_at"],
            "completed_at": datetime.now().isoformat(),
            "total_stages": self.execution_state["total_stages"],
            "completed_stages": self.execution_state["completed_stages"],
            "failed_stages": self.execution_state["failed_stages"]
        }
    
    def get_status(self) -> Dict[str, Any]:
        """Get current pipeline status.
        
        Returns:
            Pipeline status information
        """
        return {
            "pipeline_id": self.pipeline_id,
            "status": self.execution_state["status"],
            "total_stages": self.execution_state["total_stages"],
            "completed_stages": self.execution_state["completed_stages"],
            "failed_stages": self.execution_state["failed_stages"],
            "current_stage": self.execution_state["current_stage"],
            "circuit_breaker_state": self.circuit_breaker.state.value if self.circuit_breaker else None,
            "execution_metrics": {
                stage_id: metrics.get_metrics_summary()
                for stage_id, metrics in self.stage_metrics.items()
            } if self.config.enable_metrics else {},
            "error_statistics": self.error_handler.get_error_statistics()
        }
    
    def reset(self) -> None:
        """Reset pipeline to initial state."""
        self.workflow_graph.reset()
        self.execution_state = {
            "status": "pending",
            "started_at": None,
            "completed_at": None,
            "total_stages": 0,
            "completed_stages": 0,
            "failed_stages": 0,
            "current_stage": None,
            "stage_results": {},
            "errors": [],
            "metrics": {}
        }
        
        # Reset stage policies and metrics
        for policy in self.stage_policies.values():
            policy.reset()
        
        for metrics in self.stage_metrics.values():
            metrics = ExecutionMetrics()  # Reinitialize
        
        # Reset visit history
        self.stage_visit_history.clear()
        
        # Reset circuit breaker if enabled
        if self.circuit_breaker:
            self.circuit_breaker.reset()
        
        logger.info(f"Pipeline reset: {self.pipeline_id}")