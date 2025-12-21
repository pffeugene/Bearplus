"""Tests for Overseer Agent evaluation functionality."""

import pytest
import asyncio
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import UUID, uuid4
from datetime import datetime

from metadevdroid.agents import OverseerAgent, EvaluationContext
from metadevdroid.memory import (
    EvaluationDimension,
    EvaluationRubric,
    EvaluationReport,
    EvaluationResult,
    CorrectiveAction,
    get_shared_memory,
    get_default_code_agent_rubric,
)


class TestOverseerAgent:
    """Test suite for OverseerAgent."""

    @pytest.fixture
    def mock_llm(self):
        """Mock LLM for testing."""
        mock_llm = MagicMock()
        mock_llm.invoke = AsyncMock()
        return mock_llm

    @pytest.fixture
    def mock_shared_memory(self):
        """Mock shared memory for testing."""
        mock_memory = MagicMock()
        mock_memory.save_evaluation_report = MagicMock()
        mock_memory.save_sop_update = MagicMock()
        return mock_memory

    @pytest.fixture
    def sample_artifacts(self):
        """Sample artifacts for testing."""
        return {
            "code_output": "def hello_world():\n    print('Hello, World!')\n    return True",
            "test_results": {"passed": 10, "failed": 0, "coverage": 95},
            "documentation": "This is a simple hello world function with tests.",
        }

    @pytest.fixture
    def sample_context(self, sample_artifacts):
        """Sample evaluation context."""
        return EvaluationContext(
            task_id="test_task_123",
            agent_type="code_agent",
            artifacts=sample_artifacts,
            metadata={"input_parameters": {"language": "python"}},
        )

    @pytest.fixture
    def sample_rubric(self):
        """Sample evaluation rubric for testing."""
        dimensions = [
            EvaluationDimension(
                name="code_quality",
                description="Evaluates code quality",
                weight=0.5,
                scoring_rubric={
                    "excellent": 1.0,
                    "good": 0.8,
                    "poor": 0.3,
                },
                thresholds={
                    "critical": 0.5,
                    "warning": 0.7,
                },
            ),
            EvaluationDimension(
                name="functionality",
                description="Evaluates functionality",
                weight=0.5,
                scoring_rubric={
                    "works": 1.0,
                    "mostly_works": 0.7,
                    "broken": 0.2,
                },
                thresholds={
                    "critical": 0.6,
                    "warning": 0.8,
                },
            ),
        ]
        
        return EvaluationRubric(
            id=uuid4(),
            name="Test Rubric",
            description="Test evaluation rubric",
            dimensions=dimensions,
            version="1.0",
        )

    @pytest.mark.asyncio
    async def test_evaluate_agent_run_success(
        self, mock_llm, mock_shared_memory, sample_context, sample_rubric
    ):
        """Test successful evaluation of an agent run."""
        # Mock LLM response
        mock_llm.invoke.return_value = '{"score": 0.8, "reasoning": "Good code quality"}'
        
        # Create agent with mocked dependencies
        agent = OverseerAgent(
            llm=mock_llm,
            shared_memory=mock_shared_memory,
            auto_apply_sop_updates=False,
        )
        
        # Run evaluation
        report = await agent.evaluate_agent_run(sample_context, sample_rubric)
        
        # Assertions
        assert isinstance(report, EvaluationReport)
        assert report.task_id == sample_context.task_id
        assert report.agent_type == sample_context.agent_type
        assert report.overall_score > 0
        assert len(report.dimension_scores) == len(sample_rubric.dimensions)
        
        # Verify LLM was called for each dimension
        assert mock_llm.invoke.call_count == len(sample_rubric.dimensions)
        
        # Verify report was saved
        mock_shared_memory.save_evaluation_report.assert_called_once()

    @pytest.mark.asyncio
    async def test_evaluate_agent_run_with_default_rubric(
        self, mock_llm, mock_shared_memory, sample_context
    ):
        """Test evaluation using default rubric for agent type."""
        mock_llm.invoke.return_value = '{"score": 0.7, "reasoning": "Decent quality"}'
        
        agent = OverseerAgent(
            llm=mock_llm,
            shared_memory=mock_shared_memory,
        )
        
        # Should use default rubric for code_agent
        report = await agent.evaluate_agent_run(sample_context)
        
        assert isinstance(report, EvaluationReport)
        assert report.task_id == sample_context.task_id
        
        # Should have dimensions for code agent rubric
        assert len(report.dimension_scores) > 0

    @pytest.mark.asyncio
    async def test_evaluate_agent_run_llm_error(
        self, mock_llm, mock_shared_memory, sample_context, sample_rubric
    ):
        """Test handling of LLM errors during evaluation."""
        # Mock LLM to raise an exception
        mock_llm.invoke.side_effect = Exception("LLM service unavailable")
        
        agent = OverseerAgent(
            llm=mock_llm,
            shared_memory=mock_shared_memory,
        )
        
        # Should raise exception
        with pytest.raises(Exception, match="LLM service unavailable"):
            await agent.evaluate_agent_run(sample_context, sample_rubric)

    @pytest.mark.asyncio
    async def test_evaluate_agent_run_with_corrective_actions(
        self, mock_llm, mock_shared_memory, sample_context, sample_rubric
    ):
        """Test generation of corrective actions for low scores."""
        # Mock LLM to return low scores
        mock_llm.invoke.return_value = '{"score": 0.3, "reasoning": "Poor quality code"}'
        
        agent = OverseerAgent(
            llm=mock_llm,
            shared_memory=mock_shared_memory,
        )
        
        report = await agent.evaluate_agent_run(sample_context, sample_rubric)
        
        # Should have corrective actions for low scores
        assert len(report.corrective_actions) > 0
        assert any(
            action.action_type == "agent_retraining" 
            for action in report.corrective_actions
        )

    @pytest.mark.asyncio
    async def test_evaluate_agent_run_with_sop_updates(
        self, mock_llm, mock_shared_memory, sample_context, sample_rubric
    ):
        """Test automatic SOP update application when enabled."""
        mock_llm.invoke.return_value = '{"score": 0.4, "reasoning": "Needs improvement"}'
        
        agent = OverseerAgent(
            llm=mock_llm,
            shared_memory=mock_shared_memory,
            auto_apply_sop_updates=True,
        )
        
        report = await agent.evaluate_agent_run(sample_context, sample_rubric)
        
        # Should have SOP update actions
        sop_actions = [
            action for action in report.corrective_actions 
            if action.action_type == "update_sop"
        ]
        assert len(sop_actions) > 0
        
        # SOP updates should be saved
        assert mock_shared_memory.save_sop_update.called

    @pytest.mark.asyncio
    async def test_evaluate_dimension_with_json_response(
        self, mock_llm, sample_artifacts
    ):
        """Test dimension evaluation with valid JSON response."""
        mock_llm.invoke.return_value = '{"score": 0.8, "reasoning": "Good quality"}'
        
        agent = OverseerAgent(llm=mock_llm)
        
        dimension = EvaluationDimension(
            name="test_dimension",
            description="Test dimension",
            weight=1.0,
            scoring_rubric={"good": 0.8, "bad": 0.3},
            thresholds={"critical": 0.5},
        )
        
        result = await agent._evaluate_dimension(
            dimension, sample_artifacts, {}
        )
        
        assert isinstance(result, EvaluationResult)
        assert result.dimension_name == "test_dimension"
        assert result.score == 0.8
        assert result.reasoning == "Good quality"
        assert len(result.evidence) > 0

    @pytest.mark.asyncio
    async def test_evaluate_dimension_with_text_response(
        self, mock_llm, sample_artifacts
    ):
        """Test dimension evaluation with text response (fallback parsing)."""
        mock_llm.invoke.return_value = "This code is good quality, score 80%"
        
        agent = OverseerAgent(llm=mock_llm)
        
        dimension = EvaluationDimension(
            name="test_dimension",
            description="Test dimension",
            weight=1.0,
            scoring_rubric={"good": 0.8, "bad": 0.3},
            thresholds={"critical": 0.5},
        )
        
        result = await agent._evaluate_dimension(
            dimension, sample_artifacts, {}
        )
        
        assert isinstance(result, EvaluationResult)
        assert result.dimension_name == "test_dimension"
        assert 0.0 <= result.score <= 1.0

    def test_calculate_overall_score(self, sample_rubric):
        """Test weighted overall score calculation."""
        agent = OverseerAgent(llm=MagicMock())
        
        dimension_scores = [
            EvaluationResult(
                dimension_name="code_quality",
                score=0.8,
                reasoning="Good",
                evidence=[],
            ),
            EvaluationResult(
                dimension_name="functionality",
                score=0.6,
                reasoning="Decent",
                evidence=[],
            ),
        ]
        
        overall_score = agent._calculate_overall_score(
            sample_rubric, dimension_scores
        )
        
        # Should be weighted average: (0.8 * 0.5) + (0.6 * 0.5) = 0.7
        expected_score = (0.8 * 0.5) + (0.6 * 0.5)
        assert abs(overall_score - expected_score) < 0.001

    @pytest.mark.asyncio
    async def test_generate_corrective_actions_for_low_scores(
        self, mock_llm, sample_context, sample_rubric
    ):
        """Test generation of corrective actions for low-scoring dimensions."""
        agent = OverseerAgent(llm=mock_llm)
        
        dimension_scores = [
            EvaluationResult(
                dimension_name="code_quality",
                score=0.3,  # Below threshold
                reasoning="Poor quality",
                evidence=[],
            ),
            EvaluationResult(
                dimension_name="functionality",
                score=0.9,  # Above threshold
                reasoning="Good functionality",
                evidence=[],
            ),
        ]
        
        actions = await agent._generate_corrective_actions(
            sample_context, sample_rubric, dimension_scores, 0.6
        )
        
        # Should have corrective action for low-scoring dimension
        assert len(actions) > 0
        assert any(
            action.parameters.get("dimension") == "code_quality"
            for action in actions
        )

    @pytest.mark.asyncio
    async def test_batch_evaluate(self, mock_llm, mock_shared_memory):
        """Test batch evaluation of multiple tasks."""
        mock_llm.invoke.return_value = '{"score": 0.7, "reasoning": "Good"}'
        
        # Mock successful task retrieval
        mock_metadata = MagicMock()
        mock_metadata.agent_type = "code_agent"
        mock_metadata.artifacts = ["artifact1", "artifact2"]
        mock_metadata.input_parameters = {}
        mock_metadata.output_summary = {}
        
        mock_shared_memory.get_run_metadata.return_value = mock_metadata
        mock_shared_memory.get_artifact.return_value = {"test": "data"}
        
        agent = OverseerAgent(
            llm=mock_llm,
            shared_memory=mock_shared_memory,
        )
        
        reports = await agent.batch_evaluate(["task1", "task2"])
        
        assert len(reports) == 2
        assert all(isinstance(report, EvaluationReport) for report in reports)

    @pytest.mark.asyncio
    async def test_evaluate_by_task_id_not_found(self, mock_shared_memory):
        """Test evaluation when task metadata is not found."""
        mock_shared_memory.get_run_metadata.return_value = None
        
        agent = OverseerAgent(llm=MagicMock(), shared_memory=mock_shared_memory)
        
        report = await agent.evaluate_by_task_id("nonexistent_task")
        
        assert report is None

    def test_get_default_rubric_for_different_agent_types(self):
        """Test that appropriate default rubrics are returned for different agent types."""
        agent = OverseerAgent(llm=MagicMock())
        
        code_rubric = agent._get_default_rubric("code_agent")
        analysis_rubric = agent._get_default_rubric("analysis_agent")
        planning_rubric = agent._get_default_rubric("planning_agent")
        
        assert isinstance(code_rubric, EvaluationRubric)
        assert isinstance(analysis_rubric, EvaluationRubric)
        assert isinstance(planning_rubric, EvaluationRubric)
        
        # Verify different rubrics have different dimension names
        code_dims = {d.name for d in code_rubric.dimensions}
        analysis_dims = {d.name for d in analysis_rubric.dimensions}
        planning_dims = {d.name for d in planning_rubric.dimensions}
        
        assert code_dims != analysis_dims
        assert analysis_dims != planning_dims

    def test_get_evaluation_summary(self, mock_shared_memory):
        """Test getting evaluation summary statistics."""
        # Mock metrics
        mock_shared_memory.get_evaluation_metrics.return_value = {
            "total_evaluations": 10,
            "average_score": 0.75,
            "evaluations_per_pipeline": {"pipeline1": 5, "pipeline2": 5},
            "remediation_count": 3,
        }
        
        agent = OverseerAgent(llm=MagicMock(), shared_memory=mock_shared_memory)
        
        summary = agent.get_evaluation_summary("code_agent")
        
        assert summary["total_evaluations"] == 10
        assert summary["average_score"] == 0.75
        assert "pipeline1" in summary["evaluations_per_pipeline"]

    @pytest.mark.asyncio
    async def test_evaluate_dimension_missing_artifacts(self):
        """Test evaluation when artifacts are missing or malformed."""
        mock_llm = MagicMock()
        mock_llm.invoke.return_value = '{"score": 0.5, "reasoning": "Evaluated with limited data"}'
        
        agent = OverseerAgent(llm=mock_llm)
        
        dimension = EvaluationDimension(
            name="test_dimension",
            description="Test dimension",
            weight=1.0,
            scoring_rubric={"good": 0.8, "bad": 0.3},
            thresholds={"critical": 0.5},
        )
        
        # Test with empty artifacts
        result = await agent._evaluate_dimension(dimension, {}, {})
        
        assert isinstance(result, EvaluationResult)
        assert result.dimension_name == "test_dimension"
        assert result.score == 0.5  # Should handle gracefully

    @pytest.mark.asyncio
    async def test_evaluation_context_with_metadata(self):
        """Test EvaluationContext with various metadata types."""
        context = EvaluationContext(
            task_id="test_task",
            agent_type="code_agent",
            artifacts={"code": "print('hello')"},
            metadata={
                "user_id": "user123",
                "session_data": {"param1": "value1"},
                "complex_nested": {"level1": {"level2": "value"}},
            },
        )
        
        assert context.task_id == "test_task"
        assert context.agent_type == "code_agent"
        assert "user_id" in context.metadata
        assert context.start_time > 0