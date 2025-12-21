"""Workflow graph implementation using LangGraph for orchestrator stages."""

from typing import Dict, Any, Optional, List, Callable, Union
from datetime import datetime
from enum import Enum

from langgraph.graph import StateGraph, END
from langgraph.prebuilt import ToolExecutor

from metadevdroid.core.logging import get_logger
from metadevdroid.core.exceptions import MetaDevDroidException

logger = get_logger(__name__)


class StageState(str, Enum):
    """Stage execution states."""
    PENDING = "pending"
    RUNNING = "running"
    SUCCESS = "success"
    FAILURE = "failure"
    RETRYING = "retrying"
    SKIPPED = "skipped"
    CANCELLED = "cancelled"


class WorkflowStage:
    """Represents a single stage in the workflow graph."""
    
    def __init__(
        self,
        stage_id: str,
        name: str,
        func: Callable,
        on_error: Optional[Callable] = None,
        dependencies: Optional[List[str]] = None,
        condition: Optional[Callable] = None
    ):
        """Initialize workflow stage.
        
        Args:
            stage_id: Unique identifier for the stage
            name: Human-readable name
            func: Function to execute for this stage
            on_error: Error handler function
            dependencies: List of stage IDs this stage depends on
            condition: Optional condition function to determine if stage should run
        """
        self.stage_id = stage_id
        self.name = name
        self.func = func
        self.on_error = on_error
        self.dependencies = dependencies or []
        self.condition = condition
        
        self.state = StageState.PENDING
        self.error_message = None
        self.result = None
        self.start_time = None
        self.end_time = None
        
        logger.debug(f"Initialized stage: {name} ({stage_id})")
    
    def execute(self, context: Dict[str, Any]) -> Dict[str, Any]:
        """Execute the stage function.
        
        Args:
            context: Execution context
            
        Returns:
            Execution result
        """
        self.state = StageState.RUNNING
        self.start_time = datetime.now()
        
        try:
            logger.info(f"Executing stage: {self.name}")
            self.result = self.func(context)
            self.state = StageState.SUCCESS
            self.end_time = datetime.now()
            
            logger.info(f"Stage completed: {self.name}")
            return {
                "stage_id": self.stage_id,
                "stage_name": self.name,
                "status": self.state,
                "result": self.result,
                "start_time": self.start_time.isoformat(),
                "end_time": self.end_time.isoformat(),
                "duration": (self.end_time - self.start_time).total_seconds()
            }
            
        except Exception as e:
            self.state = StageState.FAILURE
            self.error_message = str(e)
            self.end_time = datetime.now()
            
            logger.error(f"Stage failed: {self.name} - {e}")
            
            error_result = {
                "stage_id": self.stage_id,
                "stage_name": self.name,
                "status": self.state,
                "error": self.error_message,
                "start_time": self.start_time.isoformat(),
                "end_time": self.end_time.isoformat(),
                "duration": (self.end_time - self.start_time).total_seconds()
            }
            
            if self.on_error:
                try:
                    self.on_error(error_result)
                except Exception as handler_error:
                    logger.error(f"Error handler failed for stage {self.name}: {handler_error}")
            
            return error_result
    
    def can_execute(self, completed_stages: set) -> bool:
        """Check if stage can be executed based on dependencies.
        
        Args:
            completed_stages: Set of completed stage IDs
            
        Returns:
            True if all dependencies are satisfied
        """
        if not self.dependencies:
            return True
        
        return all(dep in completed_stages for dep in self.dependencies)
    
    def should_execute(self, context: Dict[str, Any]) -> bool:
        """Check if stage should be executed based on condition.
        
        Args:
            context: Execution context
            
        Returns:
            True if stage should execute
        """
        if not self.condition:
            return True
        
        try:
            return self.condition(context)
        except Exception as e:
            logger.warning(f"Condition evaluation failed for stage {self.name}: {e}")
            return False


class WorkflowGraph:
    """Manages workflow graph with stage dependencies and error handling."""
    
    def __init__(self, pipeline_id: str):
        """Initialize workflow graph.
        
        Args:
            pipeline_id: Unique identifier for the pipeline
        """
        self.pipeline_id = pipeline_id
        self.stages: Dict[str, WorkflowStage] = {}
        self.execution_order: List[str] = []
        self.completed_stages: set = set()
        self.failed_stages: set = set()
        self.state = StageState.PENDING
        
        # LangGraph state graph
        self.graph = StateGraph(dict)
        self._setup_graph()
        
        logger.info(f"WorkflowGraph initialized for pipeline: {pipeline_id}")
    
    def add_stage(
        self,
        stage_id: str,
        name: str,
        func: Callable,
        on_error: Optional[Callable] = None,
        dependencies: Optional[List[str]] = None,
        condition: Optional[Callable] = None
    ) -> None:
        """Add a stage to the workflow.
        
        Args:
            stage_id: Unique identifier for the stage
            name: Human-readable name
            func: Function to execute for this stage
            on_error: Error handler function
            dependencies: List of stage IDs this stage depends on
            condition: Optional condition function
        """
        stage = WorkflowStage(stage_id, name, func, on_error, dependencies, condition)
        self.stages[stage_id] = stage
        
        # Add to LangGraph
        self.graph.add_node(stage_id, func)
        
        # Setup edges based on dependencies
        if dependencies:
            for dep in dependencies:
                if dep in self.stages:
                    self.graph.add_edge(dep, stage_id)
        
        logger.info(f"Added stage to workflow: {name} ({stage_id})")
    
    def add_edge(self, from_stage: str, to_stage: str) -> None:
        """Add explicit edge between stages.
        
        Args:
            from_stage: Source stage ID
            to_stage: Target stage ID
        """
        if from_stage in self.stages and to_stage in self.stages:
            self.graph.add_edge(from_stage, to_stage)
            logger.debug(f"Added edge: {from_stage} -> {to_stage}")
    
    def add_error_handler(self, stage_id: str, handler_func: Callable) -> None:
        """Add error handler for a specific stage.
        
        Args:
            stage_id: Stage ID to attach error handler to
            handler_func: Error handler function
        """
        if stage_id in self.stages:
            self.stages[stage_id].on_error = handler_func
            logger.debug(f"Added error handler for stage: {stage_id}")
    
    def get_executable_stages(self) -> List[str]:
        """Get list of stages that can be executed (dependencies satisfied).
        
        Returns:
            List of executable stage IDs
        """
        executable = []
        for stage_id, stage in self.stages.items():
            if (
                stage_id not in self.completed_stages
                and stage_id not in self.failed_stages
                and stage.can_execute(self.completed_stages)
                and stage.should_execute({})
            ):
                executable.append(stage_id)
        
        return executable
    
    def mark_stage_completed(self, stage_id: str, success: bool) -> None:
        """Mark a stage as completed.
        
        Args:
            stage_id: Stage ID
            success: Whether stage completed successfully
        """
        if success:
            self.completed_stages.add(stage_id)
            logger.debug(f"Stage completed successfully: {stage_id}")
        else:
            self.failed_stages.add(stage_id)
            logger.debug(f"Stage failed: {stage_id}")
    
    def is_complete(self) -> bool:
        """Check if workflow is complete.
        
        Returns:
            True if all non-optional stages are complete
        """
        all_stages_complete = len(self.completed_stages) + len(self.failed_stages) == len(self.stages)
        return all_stages_complete
    
    def has_failed_stages(self) -> bool:
        """Check if any stages have failed.
        
        Returns:
            True if any stages failed
        """
        return len(self.failed_stages) > 0
    
    def get_failed_stages(self) -> List[str]:
        """Get list of failed stage IDs.
        
        Returns:
            List of failed stage IDs
        """
        return list(self.failed_stages)
    
    def get_completed_stages(self) -> List[str]:
        """Get list of completed stage IDs.
        
        Returns:
            List of completed stage IDs
        """
        return list(self.completed_stages)
    
    def get_stage_status(self, stage_id: str) -> Optional[StageState]:
        """Get status of a specific stage.
        
        Args:
            stage_id: Stage ID
            
        Returns:
            Stage state or None if not found
        """
        if stage_id in self.stages:
            return self.stages[stage_id].state
        return None
    
    def get_workflow_summary(self) -> Dict[str, Any]:
        """Get complete workflow execution summary.
        
        Returns:
            Dictionary with workflow summary
        """
        return {
            "pipeline_id": self.pipeline_id,
            "total_stages": len(self.stages),
            "completed_stages": len(self.completed_stages),
            "failed_stages": len(self.failed_stages),
            "is_complete": self.is_complete(),
            "has_failures": self.has_failed_stages(),
            "execution_order": self.execution_order,
            "stage_details": {
                stage_id: {
                    "name": stage.name,
                    "state": stage.state,
                    "error": stage.error_message,
                    "dependencies": stage.dependencies
                }
                for stage_id, stage in self.stages.items()
            }
        }
    
    def reset(self) -> None:
        """Reset workflow state."""
        self.completed_stages.clear()
        self.failed_stages.clear()
        self.state = StageState.PENDING
        
        for stage in self.stages.values():
            stage.state = StageState.PENDING
            stage.error_message = None
            stage.result = None
            stage.start_time = None
            stage.end_time = None
        
        logger.debug(f"Workflow graph reset for pipeline: {self.pipeline_id}")
    
    def _setup_graph(self) -> None:
        """Setup the LangGraph state graph."""
        # Add start and end nodes
        self.graph.add_node("start", self._start_node)
        self.graph.add_node("end", self._end_node)
        
        # Add conditional routing
        self.graph.add_conditional_edges(
            "start",
            self._route_next_stage,
            {
                "continue": "stage",
                "complete": "end"
            }
        )
        
        # Add edges for stage execution
        self.graph.add_edge("stage", "start")
        self.graph.set_entry_point("start")
        self.graph.set_finish_point("end")
    
    def _start_node(self, state: Dict[str, Any]) -> Dict[str, Any]:
        """Start node for workflow execution."""
        self.state = StageState.RUNNING
        return state
    
    def _end_node(self, state: Dict[str, Any]) -> Dict[str, Any]:
        """End node for workflow execution."""
        self.state = StageState.SUCCESS
        return state
    
    def _route_next_stage(self, state: Dict[str, Any]) -> str:
        """Route to next stage or completion.
        
        Args:
            state: Current execution state
            
        Returns:
            Next action: "continue" or "complete"
        """
        if self.is_complete():
            return "complete"
        return "continue"