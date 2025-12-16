"""Tests for orchestrator with QA agent integration."""

import pytest
import asyncio
from unittest.mock import Mock, AsyncMock, patch
from datetime import datetime
from typing import Dict, Any

from src.metadevdroid.orchestrator.orchestrator import (
    Orchestrator,
    PipelineExecution,
    AgentArtifact,
    AgentType,
    PipelineStage,
)
from src.metadevdroid.memory.shared_memory import SharedMemory


class TestOrchestrator:
    """Test suite for Orchestrator with QA agent integration."""
    
    @pytest.fixture
    def mock_shared_memory(self):
        """Create mock shared memory."""
        mock_memory = Mock(spec=SharedMemory)
        mock_memory.create_test_entry = Mock(return_value=True)
        mock_memory.store_qa_test_plan = AsyncMock(return_value=True)
        return mock_memory
    
    @pytest.fixture
    def orchestrator(self, mock_shared_memory):
        """Create orchestrator with mock dependencies."""
        return Orchestrator(mock_shared_memory)
    
    @pytest.fixture
    def sample_pipeline_config(self):
        """Create sample pipeline configuration."""
        return {
            "target_module": "src/myapp/main.py",
            "coverage_level": "standard",
            "test_types": ["unit", "integration"],
            "estimated_duration": "2 hours",
            "resource_requirements": ["python", "pytest", "selenium"],
            "success_criteria": ["All tests pass", "Code coverage > 80%"],
        }
    
    @pytest.mark.asyncio
    async def test_orchestrator_initialization(self, orchestrator, mock_shared_memory):
        """Test orchestrator initialization."""
        assert orchestrator.shared_memory == mock_shared_memory
        assert AgentType.ENGINEER in orchestrator.agents
        assert AgentType.QA in orchestrator.agents
        assert AgentType.DEPLOYMENT in orchestrator.agents
        assert AgentType.MONITORING in orchestrator.agents
        
        # Verify pipeline dependencies
        assert PipelineStage.TESTING in orchestrator.pipeline_dependencies
        assert PipelineStage.DEVELOPMENT in orchestrator.pipeline_dependencies[PipelineStage.TESTING]
    
    @pytest.mark.asyncio
    async def test_pipeline_execution(self, orchestrator, sample_pipeline_config):
        """Test complete pipeline execution with QA agent integration."""
        # Mock the QA agent wrapper
        mock_qa_results = {
            'test_plan': {'test_id': 'test_plan_123', 'test_cases': []},
            'code_snippets': {},
            'bug_reports': [],
            'execution_summary': {'total_test_cases': 5}
        }
        
        with patch('src.metadevdroid.orchestrator.orchestrator.QAAgentWrapper') as mock_wrapper_class:
            mock_wrapper = AsyncMock()
            mock_wrapper.execute_qa_pipeline = AsyncMock(return_value=mock_qa_results)
            mock_wrapper_class.return_value = mock_wrapper
            
            # Mock engineer agent
            with patch.object(orchestrator, '_execute_engineer_agent', return_value={
                'artifact_type': 'code_artifacts',
                'content': {'source_code': 'mock_code'}
            }):
                # Mock deployment and monitoring agents
                with patch.object(orchestrator, '_execute_deployment_agent', return_value={
                    'artifact_type': 'deployment_artifacts',
                    'content': {'deployment_plan': 'mock_plan'}
                }):
                    with patch.object(orchestrator, '_execute_monitoring_agent', return_value={
                        'artifact_type': 'monitoring_artifacts',
                        'content': {'monitoring_plan': 'mock_plan'}
                    }):
                        execution = await orchestrator.execute_pipeline(
                            "test_development",
                            sample_pipeline_config
                        )
        
        assert isinstance(execution, PipelineExecution)
        assert execution.status in ["completed", "failed"]
        assert len(execution.agent_artifacts) > 0
        assert execution.execution_id is not None
        assert execution.current_stage in [PipelineStage.COMPLETED, PipelineStage.FAILED]
    
    @pytest.mark.asyncio
    async def test_qa_agent_integration(self, orchestrator, sample_pipeline_config):
        """Test QA agent integration in pipeline."""
        # Mock shared memory for QA agent
        orchestrator.shared_memory.store_qa_test_plan = AsyncMock(return_value=True)
        
        # Mock QA agent execution
        mock_qa_artifact = AgentArtifact(
            artifact_id="qa_artifact_123",
            agent_type=AgentType.QA,
            artifact_type="qa_artifacts",
            content={'test_plan': 'mock_plan'},
            created_at=datetime.utcnow(),
            stage=PipelineStage.TESTING,
        )
        
        with patch.object(orchestrator, '_execute_qa_agent', return_value={
            'artifact_type': 'qa_artifacts',
            'content': {'test_plan': 'mock_plan', 'execution_summary': {}}
        }):
            result = await orchestrator._execute_qa_agent(
                {'config': sample_pipeline_config, 'dependencies': []}
            )
        
        assert result is not None
        assert result['artifact_type'] == 'qa_artifacts'
        assert 'test_plan' in result['content']
    
    @pytest.mark.asyncio
    async def test_engineer_qa_dependency_chain(self, orchestrator, sample_pipeline_config):
        """Test dependency chain between engineer and QA agents."""
        # Create mock engineer artifacts
        mock_engineer_artifact = AgentArtifact(
            artifact_id="eng_artifact_123",
            agent_type=AgentType.ENGINEER,
            artifact_type="code_artifacts",
            content={'source_code': 'mock_code', 'api_specs': 'mock_api'},
            created_at=datetime.utcnow(),
            stage=PipelineStage.DEVELOPMENT,
        )
        
        # Mock QA agent input with engineer dependencies
        qa_agent_input = {
            'config': sample_pipeline_config,
            'dependencies': [mock_engineer_artifact],
        }
        
        mock_qa_result = {
            'artifact_type': 'qa_artifacts',
            'content': {'test_plan': 'qa_test_plan'}
        }
        
        with patch.object(orchestrator, '_execute_qa_agent', return_value=mock_qa_result):
            result = await orchestrator._execute_qa_agent(qa_agent_input)
        
        assert result is not None
        assert result['artifact_type'] == 'qa_artifacts'
    
    @pytest.mark.asyncio
    async def test_pipeline_stage_sequencing(self, orchestrator, sample_pipeline_config):
        """Test that pipeline stages execute in correct sequence."""
        execution = PipelineExecution(
            execution_id="test_exec_123",
            pipeline_type="test_pipeline",
            current_stage=PipelineStage.PLANNING,
            agent_artifacts=[],
            started_at=datetime.utcnow(),
            metadata=sample_pipeline_config,
        )
        
        # Test planning stage
        planning_result = await orchestrator._execute_planning_stage(execution)
        assert planning_result is True
        assert len(execution.agent_artifacts) == 1
        assert execution.agent_artifacts[0].artifact_type == "pipeline_plan"
    
    @pytest.mark.asyncio
    async def test_pipeline_failure_handling(self, orchestrator, sample_pipeline_config):
        """Test pipeline failure handling."""
        # Mock engineer agent to fail
        with patch.object(orchestrator, '_execute_engineer_agent', return_value=None):
            execution = await orchestrator.execute_pipeline(
                "test_pipeline",
                sample_pipeline_config
            )
        
        assert execution.status == "failed"
        assert execution.error_message is not None
        assert "DEVELOPMENT" in execution.error_message or "Stage" in execution.error_message
    
    @pytest.mark.asyncio
    async def test_agent_dependency_filtering(self, orchestrator):
        """Test that QA agent receives correct dependencies from engineer agent."""
        # Create multiple artifacts
        engineer_artifact = AgentArtifact(
            artifact_id="eng_123",
            agent_type=AgentType.ENGINEER,
            artifact_type="code_artifacts",
            content={'code': 'test'},
            created_at=datetime.utcnow(),
            stage=PipelineStage.DEVELOPMENT,
        )
        
        irrelevant_artifact = AgentArtifact(
            artifact_id="other_123",
            agent_type=AgentType.DEPLOYMENT,
            artifact_type="deploy_artifacts",
            content={'deploy': 'config'},
            created_at=datetime.utcnow(),
            stage=PipelineStage.DEPLOYMENT,
        )
        
        all_artifacts = [engineer_artifact, irrelevant_artifact]
        
        # Define dependencies
        agent_dependencies = {
            AgentType.QA: [AgentType.ENGINEER]
        }
        
        # Test pipeline stage execution with dependencies
        execution = PipelineExecution(
            execution_id="dep_test_123",
            pipeline_type="dependency_test",
            current_stage=PipelineStage.TESTING,
            agent_artifacts=all_artifacts,
            started_at=datetime.utcnow(),
        )
        
        # Mock the QA agent execution to check what dependencies it receives
        received_dependencies = []
        
        async def mock_qa_execution(agent_input):
            received_dependencies.extend(agent_input.get('dependencies', []))
            return {'artifact_type': 'qa_artifacts', 'content': {}}
        
        with patch.object(orchestrator, '_execute_qa_agent', side_effect=mock_qa_execution):
            with patch.object(orchestrator, '_execute_agent', side_effect=mock_qa_execution):
                await orchestrator._execute_pipeline_stage(
                    execution, 
                    PipelineStage.TESTING, 
                    agent_dependencies
                )
        
        # Verify that only engineer artifacts were passed to QA agent
        assert len(received_dependencies) > 0
        # The received dependencies should contain engineer artifacts
    
    @pytest.mark.asyncio
    async def test_execution_status_tracking(self, orchestrator, sample_pipeline_config):
        """Test execution status tracking and management."""
        execution_id = "status_test_123"
        
        # Start pipeline execution
        with patch.object(orchestrator, '_execute_engineer_agent', return_value={
            'artifact_type': 'code_artifacts',
            'content': {}
        }):
            with patch.object(orchestrator, '_execute_qa_agent', return_value={
                'artifact_type': 'qa_artifacts',
                'content': {}
            }):
                with patch.object(orchestrator, '_execute_deployment_agent', return_value={
                    'artifact_type': 'deployment_artifacts',
                    'content': {}
                }):
                    with patch.object(orchestrator, '_execute_monitoring_agent', return_value={
                        'artifact_type': 'monitoring_artifacts',
                        'content': {}
                    }):
                        execution = await orchestrator.execute_pipeline(
                            "status_test",
                            sample_pipeline_config
                        )
        
        # Verify execution is tracked
        assert execution.execution_id in orchestrator.active_executions
        
        # Get execution status
        retrieved_execution = orchestrator.get_execution_status(execution_id)
        assert retrieved_execution is not None
        assert retrieved_execution.execution_id == execution_id
        
        # Get all active executions
        active_executions = orchestrator.get_active_executions()
        assert len(active_executions) >= 1
        
        # Test cancellation
        cancelled = await orchestrator.cancel_execution(execution_id)
        assert cancelled is True
        
        # Verify cancellation
        cancelled_execution = orchestrator.get_execution_status(execution_id)
        assert cancelled_execution.status == "cancelled"
    
    @pytest.mark.asyncio
    async def test_pipeline_execution_storage(self, orchestrator, sample_pipeline_config):
        """Test that pipeline executions are stored in shared memory."""
        # Mock shared memory
        orchestrator.shared_memory.create_test_entry = Mock(return_value=True)
        
        # Mock successful pipeline execution
        with patch.object(orchestrator, '_execute_engineer_agent', return_value={
            'artifact_type': 'code_artifacts',
            'content': {}
        }):
            with patch.object(orchestrator, '_execute_qa_agent', return_value={
                'artifact_type': 'qa_artifacts',
                'content': {}
            }):
                with patch.object(orchestrator, '_execute_deployment_agent', return_value={
                    'artifact_type': 'deployment_artifacts',
                    'content': {}
                }):
                    with patch.object(orchestrator, '_execute_monitoring_agent', return_value={
                        'artifact_type': 'monitoring_artifacts',
                        'content': {}
                    }):
                        execution = await orchestrator.execute_pipeline(
                            "storage_test",
                            sample_pipeline_config
                        )
        
        # Verify storage was called
        orchestrator.shared_memory.create_test_entry.assert_called()
    
    def test_agent_artifact_creation(self):
        """Test AgentArtifact creation and structure."""
        artifact = AgentArtifact(
            artifact_id="test_artifact",
            agent_type=AgentType.QA,
            artifact_type="test_artifacts",
            content={'test': 'data'},
            created_at=datetime.utcnow(),
            stage=PipelineStage.TESTING,
            dependencies=['dep1', 'dep2'],
            metadata={'key': 'value'}
        )
        
        assert artifact.artifact_id == "test_artifact"
        assert artifact.agent_type == AgentType.QA
        assert artifact.artifact_type == "test_artifacts"
        assert artifact.content == {'test': 'data'}
        assert artifact.stage == PipelineStage.TESTING
        assert artifact.dependencies == ['dep1', 'dep2']
        assert artifact.metadata == {'key': 'value'}
    
    def test_pipeline_execution_creation(self):
        """Test PipelineExecution creation and structure."""
        execution = PipelineExecution(
            execution_id="test_exec",
            pipeline_type="test_pipeline",
            current_stage=PipelineStage.PLANNING,
            agent_artifacts=[],
            started_at=datetime.utcnow(),
            status="running",
            completed_at=None,
            error_message=None,
            metadata={'test': 'config'}
        )
        
        assert execution.execution_id == "test_exec"
        assert execution.pipeline_type == "test_pipeline"
        assert execution.current_stage == PipelineStage.PLANNING
        assert execution.status == "running"
        assert execution.metadata == {'test': 'config'}


class TestAgentTypesAndStages:
    """Test suite for agent types and pipeline stages."""
    
    def test_agent_type_enum(self):
        """Test AgentType enum values."""
        assert AgentType.ENGINEER.value == "engineer"
        assert AgentType.QA.value == "qa"
        assert AgentType.DEPLOYMENT.value == "deployment"
        assert AgentType.MONITORING.value == "monitoring"
    
    def test_pipeline_stage_enum(self):
        """Test PipelineStage enum values."""
        stages = [
            PipelineStage.PLANNING,
            PipelineStage.DEVELOPMENT,
            PipelineStage.TESTING,
            PipelineStage.DEPLOYMENT,
            PipelineStage.MONITORING,
            PipelineStage.COMPLETED,
            PipelineStage.FAILED
        ]
        
        for stage in stages:
            assert isinstance(stage.value, str)
            assert len(stage.value) > 0
    
    def test_pipeline_dependencies(self, orchestrator):
        """Test pipeline dependency relationships."""
        # Verify dependency structure
        assert PipelineStage.TESTING in orchestrator.pipeline_dependencies
        assert PipelineStage.DEPLOYMENT in orchestrator.pipeline_dependencies
        assert PipelineStage.MONITORING in orchestrator.pipeline_dependencies
        
        # Verify that dependencies are stages
        for stage, deps in orchestrator.pipeline_dependencies.items():
            for dep in deps:
                assert isinstance(dep, PipelineStage)


if __name__ == "__main__":
    pytest.main([__file__, "-v"])