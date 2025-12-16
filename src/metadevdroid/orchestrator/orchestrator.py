"""Agent orchestrator for coordinating multi-agent operations."""

import asyncio
import logging
from datetime import datetime
from typing import Dict, List, Optional, Any, Callable
from dataclasses import dataclass, asdict
from enum import Enum

from ..memory.shared_memory import SharedMemory


logger = logging.getLogger(__name__)


class AgentType(Enum):
    """Types of agents in the system."""
    ENGINEER = "engineer"
    QA = "qa"
    DEPLOYMENT = "deployment"
    MONITORING = "monitoring"


class PipelineStage(Enum):
    """Pipeline execution stages."""
    PLANNING = "planning"
    DEVELOPMENT = "development"
    TESTING = "testing"
    DEPLOYMENT = "deployment"
    MONITORING = "monitoring"
    COMPLETED = "completed"
    FAILED = "failed"


@dataclass
class AgentArtifact:
    """Artifact produced by an agent."""
    artifact_id: str
    agent_type: AgentType
    artifact_type: str
    content: Dict[str, Any]
    created_at: datetime
    stage: PipelineStage
    dependencies: List[str] = None
    metadata: Optional[Dict[str, Any]] = None


@dataclass
class PipelineExecution:
    """Pipeline execution state."""
    execution_id: str
    pipeline_type: str
    current_stage: PipelineStage
    agent_artifacts: List[AgentArtifact]
    started_at: datetime
    status: str = "running"  # running, completed, failed
    completed_at: Optional[datetime] = None
    error_message: Optional[str] = None
    metadata: Optional[Dict[str, Any]] = None


class Orchestrator:
    """Orchestrator for managing multi-agent pipeline execution."""
    
    def __init__(self, shared_memory: SharedMemory):
        """Initialize orchestrator.
        
        Args:
            shared_memory: Shared memory for persistence
        """
        self.shared_memory = shared_memory
        self.logger = logging.getLogger(__name__)
        self.active_executions: Dict[str, PipelineExecution] = {}
        
        # Register available agents
        self.agents = {
            AgentType.ENGINEER: self._execute_engineer_agent,
            AgentType.QA: self._execute_qa_agent,
            AgentType.DEPLOYMENT: self._execute_deployment_agent,
            AgentType.MONITORING: self._execute_monitoring_agent,
        }
        
        # Define pipeline dependencies
        self.pipeline_dependencies = {
            PipelineStage.DEVELOPMENT: [PipelineStage.PLANNING],
            PipelineStage.TESTING: [PipelineStage.DEVELOPMENT],
            PipelineStage.DEPLOYMENT: [PipelineStage.TESTING],
            PipelineStage.MONITORING: [PipelineStage.DEPLOYMENT],
        }
    
    async def execute_pipeline(
        self,
        pipeline_type: str,
        pipeline_config: Dict[str, Any],
        agent_dependencies: Optional[Dict[AgentType, List[AgentType]]] = None,
    ) -> PipelineExecution:
        """Execute a pipeline with multiple agents.
        
        Args:
            pipeline_type: Type of pipeline to execute
            pipeline_config: Configuration for the pipeline
            agent_dependencies: Dependencies between agents
            
        Returns:
            Pipeline execution results
        """
        try:
            # Generate execution ID
            execution_id = f"{pipeline_type}_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}"
            
            # Create execution record
            execution = PipelineExecution(
                execution_id=execution_id,
                pipeline_type=pipeline_type,
                current_stage=PipelineStage.PLANNING,
                agent_artifacts=[],
                started_at=datetime.utcnow(),
                metadata=pipeline_config,
            )
            
            self.active_executions[execution_id] = execution
            
            self.logger.info(f"Starting pipeline execution: {execution_id}")
            
            # Execute pipeline stages in order
            stages_order = [
                PipelineStage.PLANNING,
                PipelineStage.DEVELOPMENT,
                PipelineStage.TESTING,
                PipelineStage.DEPLOYMENT,
                PipelineStage.MONITORING,
            ]
            
            for stage in stages_order:
                try:
                    execution.current_stage = stage
                    stage_result = await self._execute_pipeline_stage(execution, stage, agent_dependencies)
                    
                    if not stage_result:
                        execution.status = "failed"
                        execution.error_message = f"Stage {stage} failed"
                        break
                        
                except Exception as e:
                    execution.status = "failed"
                    execution.error_message = f"Stage {stage} failed: {str(e)}"
                    self.logger.error(f"Pipeline stage {stage} failed: {e}")
                    break
            else:
                execution.status = "completed"
                execution.current_stage = PipelineStage.COMPLETED
            
            execution.completed_at = datetime.utcnow()
            
            # Store execution results
            await self._store_pipeline_execution(execution)
            
            self.logger.info(f"Pipeline execution completed: {execution_id} - {execution.status}")
            return execution
            
        except Exception as e:
            self.logger.error(f"Pipeline execution failed: {e}")
            raise
    
    async def _execute_pipeline_stage(
        self,
        execution: PipelineExecution,
        stage: PipelineStage,
        agent_dependencies: Optional[Dict[AgentType, List[AgentType]]] = None,
    ) -> bool:
        """Execute a specific pipeline stage.
        
        Args:
            execution: Current pipeline execution
            stage: Stage to execute
            agent_dependencies: Agent dependencies
            
        Returns:
            True if stage executed successfully
        """
        try:
            self.logger.info(f"Executing pipeline stage: {stage}")
            
            if stage == PipelineStage.PLANNING:
                return await self._execute_planning_stage(execution)
            
            elif stage == PipelineStage.DEVELOPMENT:
                # Execute engineer agent
                engineer_artifact = await self._execute_agent(
                    AgentType.ENGINEER,
                    execution.metadata,
                    execution.agent_artifacts
                )
                if engineer_artifact:
                    execution.agent_artifacts.append(engineer_artifact)
                    return True
                return False
            
            elif stage == PipelineStage.TESTING:
                # Execute QA agent with engineer artifacts as input
                qa_dependencies = execution.agent_artifacts
                if agent_dependencies and AgentType.QA in agent_dependencies:
                    # Filter artifacts based on dependencies
                    required_types = agent_dependencies[AgentType.QA]
                    qa_dependencies = [
                        a for a in execution.agent_artifacts 
                        if a.agent_type in required_types
                    ]
                
                qa_artifact = await self._execute_agent(
                    AgentType.QA,
                    execution.metadata,
                    qa_dependencies
                )
                if qa_artifact:
                    execution.agent_artifacts.append(qa_artifact)
                    return True
                return False
            
            elif stage == PipelineStage.DEPLOYMENT:
                # Execute deployment agent with all previous artifacts
                deployment_artifact = await self._execute_agent(
                    AgentType.DEPLOYMENT,
                    execution.metadata,
                    execution.agent_artifacts
                )
                if deployment_artifact:
                    execution.agent_artifacts.append(deployment_artifact)
                    return True
                return False
            
            elif stage == PipelineStage.MONITORING:
                # Execute monitoring agent with all artifacts
                monitoring_artifact = await self._execute_agent(
                    AgentType.MONITORING,
                    execution.metadata,
                    execution.agent_artifacts
                )
                if monitoring_artifact:
                    execution.agent_artifacts.append(monitoring_artifact)
                    return True
                return False
            
            else:
                self.logger.warning(f"Unknown pipeline stage: {stage}")
                return False
                
        except Exception as e:
            self.logger.error(f"Error executing pipeline stage {stage}: {e}")
            return False
    
    async def _execute_planning_stage(self, execution: PipelineExecution) -> bool:
        """Execute planning stage.
        
        Args:
            execution: Current pipeline execution
            
        Returns:
            True if planning stage completed successfully
        """
        try:
            # Analyze pipeline configuration
            config = execution.metadata
            
            # Create planning artifact
            planning_artifact = AgentArtifact(
                artifact_id=f"{execution.execution_id}_planning",
                agent_type=AgentType.ENGINEER,  # Planning is typically done by engineer
                artifact_type="pipeline_plan",
                content={
                    'pipeline_type': execution.pipeline_type,
                    'stages_defined': [stage.value for stage in PipelineStage],
                    'estimated_duration': config.get('estimated_duration', '1 hour'),
                    'resource_requirements': config.get('resource_requirements', []),
                    'success_criteria': config.get('success_criteria', []),
                },
                created_at=datetime.utcnow(),
                stage=PipelineStage.PLANNING,
            )
            
            execution.agent_artifacts.append(planning_artifact)
            
            self.logger.info("Planning stage completed successfully")
            return True
            
        except Exception as e:
            self.logger.error(f"Error in planning stage: {e}")
            return False
    
    async def _execute_agent(
        self,
        agent_type: AgentType,
        agent_config: Dict[str, Any],
        dependencies: List[AgentArtifact],
    ) -> Optional[AgentArtifact]:
        """Execute a specific agent.
        
        Args:
            agent_type: Type of agent to execute
            agent_config: Agent configuration
            dependencies: Artifact dependencies
            
        Returns:
            Agent artifact if execution successful
        """
        try:
            # Get agent execution function
            agent_func = self.agents.get(agent_type)
            if not agent_func:
                self.logger.error(f"Agent type not supported: {agent_type}")
                return None
            
            # Prepare agent input
            agent_input = {
                'config': agent_config,
                'dependencies': [asdict(dep) for dep in dependencies],
                'execution_context': {
                    'timestamp': datetime.utcnow().isoformat(),
                    'dependency_count': len(dependencies),
                }
            }
            
            # Execute agent
            result = await agent_func(agent_input)
            
            if result:
                artifact = AgentArtifact(
                    artifact_id=f"{agent_type.value}_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}",
                    agent_type=agent_type,
                    artifact_type=result.get('artifact_type', 'unknown'),
                    content=result.get('content', {}),
                    created_at=datetime.utcnow(),
                    stage=PipelineStage.TESTING if agent_type == AgentType.QA else PipelineStage.DEVELOPMENT,
                    dependencies=[dep.artifact_id for dep in dependencies],
                )
                
                self.logger.info(f"Agent {agent_type.value} executed successfully")
                return artifact
            
            return None
            
        except Exception as e:
            self.logger.error(f"Error executing agent {agent_type}: {e}")
            return None
    
    async def _execute_engineer_agent(self, agent_input: Dict[str, Any]) -> Dict[str, Any]:
        """Execute engineer agent logic.
        
        Args:
            agent_input: Agent input data
            
        Returns:
            Agent execution result
        """
        # This is a placeholder for actual engineer agent logic
        # In a real implementation, this would call the actual engineer agent
        
        return {
            'artifact_type': 'code_artifacts',
            'content': {
                'source_code': 'Generated source code',
                'documentation': 'Generated documentation',
                'api_specs': 'Generated API specifications',
            }
        }
    
    async def _execute_qa_agent(self, agent_input: Dict[str, Any]) -> Dict[str, Any]:
        """Execute QA agent logic with engineer artifacts.
        
        Args:
            agent_input: Agent input data including engineer dependencies
            
        Returns:
            QA agent execution result
        """
        try:
            # Import QA agent here to avoid circular imports
            from .qa_agent_wrapper import QAAgentWrapper
            from ..agents.qa import QAConfiguration, TestType, CoverageLevel
            
            # Create QA agent wrapper
            qa_wrapper = QAAgentWrapper(self.shared_memory)
            
            # Extract engineer artifacts from dependencies
            engineer_artifacts = {}
            for dep in agent_input.get('dependencies', []):
                if dep.get('agent_type') == 'engineer':
                    engineer_artifacts.update(dep.get('content', {}))
            
            # Create QA configuration
            qa_config = QAConfiguration(
                target_module=agent_input['config'].get('target_module', 'unknown'),
                coverage_level=CoverageLevel(agent_input['config'].get('coverage_level', 'standard')),
                test_types=[TestType(t) for t in agent_input['config'].get('test_types', ['unit'])],
                engineer_artifacts=engineer_artifacts,
            )
            
            # Execute QA pipeline
            qa_results = await qa_wrapper.execute_qa_pipeline(qa_config)
            
            return {
                'artifact_type': 'qa_artifacts',
                'content': qa_results,
            }
            
        except Exception as e:
            self.logger.error(f"Error executing QA agent: {e}")
            return None
    
    async def _execute_deployment_agent(self, agent_input: Dict[str, Any]) -> Dict[str, Any]:
        """Execute deployment agent logic.
        
        Args:
            agent_input: Agent input data
            
        Returns:
            Agent execution result
        """
        # Placeholder for deployment agent logic
        return {
            'artifact_type': 'deployment_artifacts',
            'content': {
                'deployment_plan': 'Generated deployment plan',
                'infrastructure_config': 'Infrastructure configuration',
            }
        }
    
    async def _execute_monitoring_agent(self, agent_input: Dict[str, Any]) -> Dict[str, Any]:
        """Execute monitoring agent logic.
        
        Args:
            agent_input: Agent input data
            
        Returns:
            Agent execution result
        """
        # Placeholder for monitoring agent logic
        return {
            'artifact_type': 'monitoring_artifacts',
            'content': {
                'monitoring_plan': 'Generated monitoring plan',
                'alerting_config': 'Alerting configuration',
            }
        }
    
    async def _store_pipeline_execution(self, execution: PipelineExecution) -> None:
        """Store pipeline execution in shared memory.
        
        Args:
            execution: Pipeline execution to store
        """
        try:
            # Store execution summary in SQLite
            self.shared_memory.sqlite.create_test_entry(
                test_id=execution.execution_id,
                test_name=f"Pipeline {execution.pipeline_type}",
                test_type="integration",
                module_path="orchestrator",
                coverage_level="comprehensive",
                metadata={
                    'pipeline_type': execution.pipeline_type,
                    'status': execution.status,
                    'stage': execution.current_stage.value,
                    'artifacts_count': len(execution.agent_artifacts),
                    'duration_ms': (
                        (execution.completed_at - execution.started_at).total_seconds() * 1000
                        if execution.completed_at else None
                    ),
                }
            )
            
        except Exception as e:
            self.logger.error(f"Error storing pipeline execution: {e}")
    
    def get_execution_status(self, execution_id: str) -> Optional[PipelineExecution]:
        """Get status of a pipeline execution.
        
        Args:
            execution_id: Execution identifier
            
        Returns:
            Pipeline execution or None if not found
        """
        return self.active_executions.get(execution_id)
    
    def get_active_executions(self) -> List[PipelineExecution]:
        """Get all active pipeline executions.
        
        Returns:
            List of active executions
        """
        return list(self.active_executions.values())
    
    async def cancel_execution(self, execution_id: str) -> bool:
        """Cancel a pipeline execution.
        
        Args:
            execution_id: Execution identifier
            
        Returns:
            True if execution was cancelled
        """
        try:
            if execution_id in self.active_executions:
                execution = self.active_executions[execution_id]
                execution.status = "cancelled"
                execution.completed_at = datetime.utcnow()
                
                self.logger.info(f"Cancelled pipeline execution: {execution_id}")
                return True
            
            return False
            
        except Exception as e:
            self.logger.error(f"Error cancelling execution {execution_id}: {e}")
            return False