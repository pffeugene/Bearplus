"""
Integration tests for multi-agent workflows
"""
import pytest
from unittest.mock import AsyncMock

from src.orchestrator.core.interfaces import AgentRegistry
from src.orchestrator.orchestrator import Orchestrator, WorkflowManager, WorkflowStep
from src.orchestrator.agents import AgentFactory


class TestMultiAgentWorkflows:
    """Test multi-agent workflow execution"""

    @pytest.mark.asyncio
    async def test_simple_workflow_execution(self, mock_agents):
        """Test a simple two-step workflow"""
        # Setup
        registry = AgentRegistry()
        workflow_manager = WorkflowManager(registry)
        
        # Register agents
        for agent in mock_agents.values():
            registry.register(agent)
        
        # Create workflow
        workflow = workflow_manager.create_workflow(
            "simple_workflow",
            "Simple Two-Step Workflow",
            "A basic workflow with two agents"
        )
        
        # Add steps
        step1 = WorkflowStep("analyze", "analysis", "analyze_data")
        step2 = WorkflowStep("generate", "generation", "generate_text")
        
        step2.add_dependency("analyze")
        
        workflow.add_step(step1)
        workflow.add_step(step2)
        workflow.set_entry_point("analyze")
        
        # Execute workflow
        result = await workflow_manager.execute_workflow(
            "simple_workflow",
            {"input_data": "test data for analysis"}
        )
        
        # Verify results
        assert result["status"] == "completed"
        assert result["summary"]["steps_completed"] == 2
        assert result["summary"]["steps_failed"] == 0
        
        # Check that step results are in context
        assert "step_analyze_result" in result["context"].data
        assert "step_generate_result" in result["context"].data

    @pytest.mark.asyncio
    async def test_workflow_with_validation(self, mock_agents):
        """Test workflow with analysis, generation, and validation"""
        # Setup
        registry = AgentRegistry()
        workflow_manager = WorkflowManager(registry)
        
        # Register agents
        for agent in mock_agents.values():
            registry.register(agent)
        
        # Create workflow
        workflow = workflow_manager.create_workflow(
            "validated_workflow",
            "Validated Content Generation",
            "Generate content then validate it"
        )
        
        # Add steps
        step1 = WorkflowStep("analyze", "analysis", "analyze_data")
        step2 = WorkflowStep("generate", "generation", "generate_text")
        step3 = WorkflowStep("validate", "validation", "validate_data")
        
        # Set dependencies
        step2.add_dependency("analyze")
        step3.add_dependency("generate")
        
        workflow.add_step(step1)
        workflow.add_step(step2)
        workflow.add_step(step3)
        workflow.set_entry_point("analyze")
        
        # Execute workflow
        result = await workflow_manager.execute_workflow(
            "validated_workflow",
            {
                "input_text": "Generate a professional summary",
                "validation_criteria": "professional tone"
            }
        )
        
        # Verify results
        assert result["status"] == "completed"
        assert result["summary"]["steps_completed"] == 3
        assert result["summary"]["steps_failed"] == 0

    @pytest.mark.asyncio
    async def test_workflow_execution_failure(self, mock_agents):
        """Test workflow execution with agent failure"""
        # Setup
        registry = AgentRegistry()
        workflow_manager = WorkflowManager(registry)
        
        # Create a failing mock agent
        from src.orchestrator.agents import MockLLMAgent
        failing_agent = MockLLMAgent("failing_agent", {"processing_delay": 0.01})
        
        # Override execute_task to simulate failure
        async def failing_execute_task(task_data):
            from src.orchestrator.core.interfaces import AgentResponse
            return AgentResponse(success=False, error="Simulated failure")
        
        failing_agent.execute_task = failing_execute_task
        
        # Register agents
        registry.register(mock_agents["analysis"])
        registry.register(failing_agent)
        
        # Create workflow
        workflow = workflow_manager.create_workflow(
            "failing_workflow",
            "Workflow with Failure",
            "A workflow that will fail"
        )
        
        # Add steps
        step1 = WorkflowStep("analyze", "analysis", "analyze_data")
        step2 = WorkflowStep("fail", "failing_agent", "cause_failure")
        
        step2.add_dependency("analyze")
        
        workflow.add_step(step1)
        workflow.add_step(step2)
        workflow.set_entry_point("analyze")
        
        # Execute workflow
        result = await workflow_manager.execute_workflow(
            "failing_workflow",
            {"test_data": "sample"}
        )
        
        # Verify failure handling
        assert result["status"] == "failed"
        assert result["summary"]["steps_completed"] == 1
        assert result["summary"]["steps_failed"] == 1
        assert result["summary"]["error"] is not None

    @pytest.mark.asyncio
    async def test_workflow_circular_dependency_detection(self):
        """Test detection of circular dependencies"""
        registry = AgentRegistry()
        workflow_manager = WorkflowManager(registry)
        
        workflow = workflow_manager.create_workflow(
            "circular_workflow",
            "Circular Dependency Workflow",
            "This should fail due to circular dependency"
        )
        
        # Add steps with circular dependencies
        step1 = WorkflowStep("step1", "analysis", "task1")
        step2 = WorkflowStep("step2", "generation", "task2")
        step3 = WorkflowStep("step3", "validation", "task3")
        
        # Create circular dependency: step1 -> step2 -> step3 -> step1
        step2.add_dependency("step1")
        step3.add_dependency("step2")
        step1.add_dependency("step3")  # This creates the circle
        
        workflow.add_step(step1)
        workflow.add_step(step2)
        workflow.add_step(step3)
        workflow.set_entry_point("step1")
        
        # Should raise ValueError due to circular dependency
        with pytest.raises(ValueError, match="Circular dependency"):
            workflow.get_execution_order()

    @pytest.mark.asyncio
    async def test_workflow_conditional_execution(self, mock_agents):
        """Test workflow with conditional step execution"""
        registry = AgentRegistry()
        workflow_manager = WorkflowManager(registry)
        
        # Register agents
        for agent in mock_agents.values():
            registry.register(agent)
        
        workflow = workflow_manager.create_workflow(
            "conditional_workflow",
            "Conditional Workflow",
            "Workflow with conditional step execution"
        )
        
        # Add steps
        step1 = WorkflowStep("analyze", "analysis", "analyze_data")
        step2 = WorkflowStep("generate", "generation", "generate_text")
        step3 = WorkflowStep("validate", "validation", "validate_data")
        
        step2.add_dependency("analyze")
        step3.add_dependency("analyze")
        
        # Set condition for step3 to only execute if analysis confidence > 0.8
        def high_confidence_condition(context):
            analyze_result = context.get_data("step_analyze_result")
            if analyze_result and "confidence" in analyze_result:
                return analyze_result["confidence"] > 0.8
            return False
        
        step3.set_condition(high_confidence_condition)
        
        workflow.add_step(step1)
        workflow.add_step(step2)
        workflow.add_step(step3)
        workflow.set_entry_point("analyze")
        
        # Execute with high confidence data
        result = await workflow_manager.execute_workflow(
            "conditional_workflow",
            {
                "input_data": "high confidence test data",
                "force_high_confidence": True
            }
        )
        
        # Should execute all steps due to high confidence
        assert result["status"] == "completed"
        assert result["summary"]["steps_completed"] == 3

    @pytest.mark.asyncio
    async def test_workflow_with_coordinator(self, mock_agents):
        """Test workflow execution with coordinator agent"""
        registry = AgentRegistry()
        workflow_manager = WorkflowManager(registry)
        
        # Register all agents
        for agent in mock_agents.values():
            registry.register(agent)
        
        workflow = workflow_manager.create_workflow(
            "coordinated_workflow",
            "Coordinated Workflow",
            "Workflow coordinated by coordinator agent"
        )
        
        # Add coordinator step and regular steps
        coord_step = WorkflowStep("coordinate", "coordinator", "coordinate_workflow")
        analyze_step = WorkflowStep("analyze", "analysis", "analyze_data")
        
        analyze_step.add_dependency("coordinate")
        
        workflow.add_step(coord_step)
        workflow.add_step(analyze_step)
        workflow.set_entry_point("coordinate")
        
        # Execute workflow
        result = await workflow_manager.execute_workflow(
            "coordinated_workflow",
            {"workflow_type": "analysis_workflow"}
        )
        
        # Verify coordinator was involved
        assert result["status"] == "completed"
        assert result["summary"]["steps_completed"] == 2

    @pytest.mark.asyncio
    async def test_workflow_manager_integration(self, mock_agents):
        """Test WorkflowManager integration with multiple workflows"""
        registry = AgentRegistry()
        workflow_manager = WorkflowManager(registry)
        
        # Register agents
        for agent in mock_agents.values():
            registry.register(agent)
        
        # Create workflow 1
        workflow1 = workflow_manager.create_workflow(
            "workflow_1", "Analysis Workflow", "First workflow"
        )
        step1 = WorkflowStep("analyze", "analysis", "analyze_data")
        workflow1.add_step(step1)
        workflow1.set_entry_point("analyze")
        
        # Create workflow 2
        workflow2 = workflow_manager.create_workflow(
            "workflow_2", "Generation Workflow", "Second workflow"
        )
        step2 = WorkflowStep("generate", "generation", "generate_text")
        workflow2.add_step(step2)
        workflow2.set_entry_point("generate")
        
        # Verify workflows are registered
        assert "workflow_1" in workflow_manager.list_workflows()
        assert "workflow_2" in workflow_manager.list_workflows()
        
        # Execute both workflows
        result1 = await workflow_manager.execute_workflow("workflow_1", {"data": "test1"})
        result2 = await workflow_manager.execute_workflow("workflow_2", {"prompt": "test2"})
        
        assert result1["status"] == "completed"
        assert result2["status"] == "completed"

    @pytest.mark.asyncio
    async def test_orchestrator_integration(self, mock_agents):
        """Test full orchestrator integration"""
        registry = AgentRegistry()
        
        # Register agents
        for agent in mock_agents.values():
            registry.register(agent)
        
        orchestrator = Orchestrator(registry)
        
        # Start orchestrator
        success = await orchestrator.start()
        assert success is True
        assert orchestrator.is_running is True
        
        # Create and execute workflow via orchestrator
        workflow_config = {
            "id": "orchestrator_workflow",
            "name": "Orchestrator Test Workflow",
            "description": "Test workflow via orchestrator",
            "steps": [
                {
                    "id": "analyze",
                    "agent_type": "analysis",
                    "action": "analyze_data",
                    "dependencies": []
                },
                {
                    "id": "generate",
                    "agent_type": "generation",
                    "action": "generate_text",
                    "dependencies": ["analyze"]
                }
            ],
            "entry_point": "analyze",
            "initial_data": {"input": "orchestrator test"}
        }
        
        result = await orchestrator.create_and_execute_workflow(workflow_config)
        
        # Verify results
        assert result["status"] == "completed"
        assert result["summary"]["steps_completed"] == 2
        
        # Check orchestrator status
        status = orchestrator.get_status()
        assert status["is_running"] is True
        assert status["workflows_count"] == 1
        assert status["registered_agents"] == 4
        
        # Stop orchestrator
        await orchestrator.stop()
        assert orchestrator.is_running is False

    @pytest.mark.asyncio
    async def test_workflow_execution_timing(self, mock_agents):
        """Test workflow execution timing"""
        registry = AgentRegistry()
        workflow_manager = WorkflowManager(registry)
        
        # Register agents with known delays
        mock_agents["analysis"].config["processing_delay"] = 0.1
        mock_agents["generation"].config["processing_delay"] = 0.1
        
        for agent in mock_agents.values():
            registry.register(agent)
        
        workflow = workflow_manager.create_workflow(
            "timing_workflow",
            "Timing Test Workflow",
            "Test workflow execution timing"
        )
        
        step1 = WorkflowStep("analyze", "analysis", "analyze_data")
        step2 = WorkflowStep("generate", "generation", "generate_text")
        
        step2.add_dependency("analyze")
        
        workflow.add_step(step1)
        workflow.add_step(step2)
        workflow.set_entry_point("analyze")
        
        import time
        
        start_time = time.time()
        result = await workflow_manager.execute_workflow("timing_workflow", {"data": "timing_test"})
        end_time = time.time()
        
        execution_time = end_time - start_time
        
        # Should take at least 0.2 seconds (0.1 + 0.1 for both agents)
        assert execution_time >= 0.18  # Allow some tolerance
        assert result["summary"]["execution_time"] >= 0.18

    @pytest.mark.asyncio
    async def test_workflow_data_passing(self, mock_agents):
        """Test data passing between workflow steps"""
        registry = AgentRegistry()
        workflow_manager = WorkflowManager(registry)
        
        # Register agents
        for agent in mock_agents.values():
            registry.register(agent)
        
        workflow = workflow_manager.create_workflow(
            "data_flow_workflow",
            "Data Flow Workflow",
            "Test data passing between steps"
        )
        
        step1 = WorkflowStep("analyze", "analysis", "analyze_data")
        step2 = WorkflowStep("generate", "generation", "generate_text", {
            "use_analysis_result": True
        })
        
        step2.add_dependency("analyze")
        
        workflow.add_step(step1)
        workflow.add_step(step2)
        workflow.set_entry_point("analyze")
        
        # Execute workflow
        result = await workflow_manager.execute_workflow(
            "data_flow_workflow",
            {"initial_data": "sample data for analysis"}
        )
        
        # Verify data flow
        assert result["status"] == "completed"
        
        # Check that step 1 result is available in context
        analyze_result = result["context"].get_data("step_analyze_result")
        assert analyze_result is not None
        
        # Check that step 2 can access step 1 data through context
        generate_result = result["context"].get_data("step_generate_result")
        assert generate_result is not None

    @pytest.mark.asyncio
    async def test_workflow_cleanup(self, mock_agents):
        """Test workflow execution history cleanup"""
        registry = AgentRegistry()
        workflow_manager = WorkflowManager(registry)
        
        # Register agents
        for agent in mock_agents.values():
            registry.register(agent)
        
        # Create and execute multiple workflows
        for i in range(5):
            workflow = workflow_manager.create_workflow(
                f"cleanup_workflow_{i}",
                f"Cleanup Test Workflow {i}",
                f"Test workflow {i} for cleanup"
            )
            
            step = WorkflowStep(f"step_{i}", "analysis", "analyze_data")
            workflow.add_step(step)
            workflow.set_entry_point(f"step_{i}")
            
            await workflow_manager.execute_workflow(f"cleanup_workflow_{i}", {"data": f"test_{i}"})
        
        # Verify executions are tracked
        initial_count = len(workflow_manager.running_executions)
        assert initial_count == 5
        
        # Cleanup old executions
        cleaned = workflow_manager.cleanup_completed_executions(max_age_hours=0)  # Immediate cleanup
        assert cleaned == 5
        
        # Verify cleanup
        final_count = len(workflow_manager.running_executions)
        assert final_count == 0