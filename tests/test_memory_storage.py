"""Tests for memory storage and evaluation schemas."""

import pytest
from uuid import UUID, uuid4
from datetime import datetime
from unittest.mock import MagicMock

from metadevdroid.memory import (
    SharedMemoryStore,
    EvaluationRubric,
    EvaluationDimension,
    EvaluationReport,
    EvaluationResult,
    CorrectiveAction,
    RunMetadata,
    SOPUpdate,
    get_default_code_agent_rubric,
)


class TestEvaluationSchemas:
    """Test suite for evaluation data schemas."""

    def test_evaluation_dimension_creation(self):
        """Test creating evaluation dimensions."""
        dimension = EvaluationDimension(
            name="code_quality",
            description="Evaluates code quality",
            weight=0.3,
            scoring_rubric={
                "excellent": 1.0,
                "good": 0.8,
                "poor": 0.3,
            },
            thresholds={
                "critical": 0.5,
                "warning": 0.7,
            },
        )
        
        assert dimension.name == "code_quality"
        assert dimension.weight == 0.3
        assert "excellent" in dimension.scoring_rubric
        assert dimension.thresholds["critical"] == 0.5

    def test_evaluation_rubric_creation(self):
        """Test creating evaluation rubrics."""
        dimensions = [
            EvaluationDimension(
                name="test_dimension",
                description="Test dimension",
                weight=1.0,
                scoring_rubric={"good": 0.8},
                thresholds={},
            )
        ]
        
        rubric = EvaluationRubric(
            name="Test Rubric",
            description="Test evaluation rubric",
            dimensions=dimensions,
            version="1.0",
        )
        
        assert rubric.name == "Test Rubric"
        assert len(rubric.dimensions) == 1
        assert rubric.version == "1.0"
        assert isinstance(rubric.id, UUID)

    def test_evaluation_result_creation(self):
        """Test creating test_evaluation_result evaluation results."""
        result = EvaluationResult(
            dimension_name="code_quality",
            score=0.8,
            reasoning="Good code quality",
            evidence=["Evidence 1", "Evidence 2"],
        )
        
        assert result.dimension_name == "code_quality"
        assert result.score == 0.8
        assert len(result.evidence) == 2

    def test_corrective_action_creation(self):
        """Test creating corrective actions."""
        action = CorrectiveAction(
            action_type="agent_retraining",
            description="Agent needs retraining",
            priority="high",
            parameters={"dimension": "code_quality", "target_score": 0.8},
        )
        
        assert action.action_type == "agent_retraining"
        assert action.priority == "high"
        assert action.parameters["dimension"] == "code_quality"

    def test_evaluation_report_creation(self):
        """Test creating evaluation reports."""
        result = EvaluationResult(
            dimension_name="test",
            score=0.8,
            reasoning="Good",
            evidence=[],
        )
        
        action = CorrectiveAction(
            action_type="update_sop",
            description="Update SOP",
            priority="medium",
            parameters={},
        )
        
        report = EvaluationReport(
            task_id="test_task",
            agent_type="code_agent",
            rubric_id=uuid4(),
            overall_score=0.8,
            dimension_scores=[result],
            corrective_actions=[action],
            artifacts_evaluated=["artifact1"],
        )
        
        assert report.task_id == "test_task"
        assert report.overall_score == 0.8
        assert len(report.dimension_scores) == 1
        assert len(report.corrective_actions) == 1

    def test_run_metadata_creation(self):
        """Test creating run metadata."""
        metadata = RunMetadata(
            task_id="test_task",
            agent_type="code_agent",
            start_time=datetime.utcnow(),
            status="completed",
            artifacts=["artifact1", "artifact2"],
            input_parameters={"param1": "value1"},
            output_summary={"result": "success"},
        )
        
        assert metadata.task_id == "test_task"
        assert metadata.agent_type == "code_agent"
        assert metadata.status == "completed"
        assert len(metadata.artifacts) == 2

    def test_sop_update_creation(self):
        """Test creating SOP updates."""
        update = SOPUpdate(
            sop_name="code_agent_guidelines",
            update_type="quality_improvement",
            content="Update content",
            rationale="Low quality scores detected",
            evaluation_report_id=uuid4(),
        )
        
        assert update.sop_name == "code_agent_guidelines"
        assert update.update_type == "quality_improvement"
        assert not update.applied  # Default value

    def test_evaluation_report_serialization(self):
        """Test evaluation report JSON serialization."""
        report = EvaluationReport(
            task_id="test_task",
            agent_type="code_agent",
            rubric_id=uuid4(),
            overall_score=0.8,
            dimension_scores=[],
            corrective_actions=[],
            artifacts_evaluated=[],
        )
        
        # Should be serializable to JSON
        import json
        json_str = json.dumps(report.model_dump(), default=str)
        assert "test_task" in json_str
        assert "0.8" in json_str

    def test_default_rubric_creation(self):
        """Test creation of default evaluation rubrics."""
        rubric = get_default_code_agent_rubric()
        
        assert rubric.name == "Code Agent Evaluation"
        assert len(rubric.dimensions) > 0
        
        # Check that dimensions have required fields
        for dimension in rubric.dimensions:
            assert dimension.name
            assert dimension.description
            assert 0 <= dimension.weight <= 1
            assert dimension.scoring_rubric
            assert len(dimension.scoring_rubric) > 0


class TestSharedMemoryStore:
    """Test suite for SharedMemoryStore."""

    @pytest.fixture
    def mock_store(self):
        """Create a mock SharedMemoryStore for testing."""
        # Create mock Redis and SQLAlchemy components
        mock_redis = MagicMock()
        mock_engine = MagicMock()
        
        store = SharedMemoryStore("redis://localhost:6379", "sqlite:///test.db")
        store.redis_client = mock_redis
        store.engine = mock_engine
        
        return store

    def test_store_creation(self, mock_store):
        """Test creating a SharedMemoryStore."""
        assert mock_store.redis_client is not None
        assert mock_store.engine is not None

    def test_save_evaluation_rubric(self, mock_store):
        """Test saving evaluation rubric."""
        rubric = EvaluationRubric(
            name="Test Rubric",
            description="Test",
            dimensions=[],
            version="1.0",
        )
        
        # Mock the session
        mock_session = MagicMock()
        mock_store.engine.begin.return_value.__enter__.return_value = mock_session
        
        result = mock_store.save_evaluation_rubric(rubric)
        
        assert isinstance(result, UUID)
        mock_session.add.assert_called_once()
        mock_session.commit.assert_called_once()

    def test_get_evaluation_rubric(self, mock_store):
        """Test retrieving evaluation rubric."""
        rubric = EvaluationRubric(
            name="Test Rubric",
            description="Test",
            dimensions=[],
            version="1.0",
        )
        
        # Mock the session and result

        mock_session = MagicMock()
        mock_session.exec.return_value.first.return_value = rubric
        mock_store.engine.begin.return_value.__enter__.return_value = mock_session
        
        result = mock_store.get_evaluation_rubric(rubric.id)
        
        assert result == rubric
        mock_session.exec.assert_called_once()

    def test_store_artifact(self, mock_store):
        """Test storing artifacts in Redis."""
        artifact_data = {"test": "data", "number": 42}
        
        result = mock_store.store_artifact("test_id", artifact_data, ttl=3600)
        
        assert result is True
        mock_store.redis_client.setex.assert_called_once()
        # Verify the call arguments
        call_args = mock_store.redis_client.setex.call_args
        assert call_args[0][0] == "artifact:test_id"  # key
        assert call_args[0][1] == 3600  # ttl

    def test_get_artifact(self, mock_store):
        """Test retrieving artifacts from Redis."""
        artifact_data = {"test": "data"}
        mock_store.redis_client.get.return_value = '{"test": "data"}'
        
        result = mock_store.get_artifact("test_id")
        
        assert result == artifact_data
        mock_store.redis_client.get.assert_called_once_with("artifact:test_id")

    def test_get_artifact_not_found(self, mock_store):
        """Test retrieving non-existent artifact."""
        mock_store.redis_client.get.return_value = None
        
        result = mock_store.get_artifact("nonexistent")
        
        assert result is None

    def test_save_run_metadata(self, mock_store):
        """Test saving run metadata."""
        metadata = RunMetadata(
            task_id="test_task",
            agent_type="code_agent",
            start_time=datetime.utcnow(),
            status="running",
            artifacts=[],
        )
        
        mock_session = MagicMock()
        mock_store.engine.begin.return_value.__enter__.return_value = mock_session
        
        result = mock_store.save_run_metadata(metadata)
        
        assert isinstance(result, UUID)
        mock_session.add.assert_called_once()
        mock_session.commit.assert_called_once()

    def test_get_run_metadata(self, mock_store):
        """Test retrieving run metadata."""
        metadata = RunMetadata(
            task_id="test_task",
            agent_type="code_agent",
            start_time=datetime.utcnow(),
            status="completed",
            artifacts=[],
        )
        
        mock_session = MagicMock()
        mock_session.exec.return_value.first.return_value = metadata
        mock_store.engine.begin.return_value.__enter__.return_value = mock_session
        
        result = mock_store.get_run_metadata("test_task")
        
        assert result == metadata

    def test_save_evaluation_report(self, mock_store):
        """Test saving evaluation report."""
        report = EvaluationReport(
            task_id="test_task",
            agent_type="code_agent",
            rubric_id=uuid4(),
            overall_score=0.8,
            dimension_scores=[],
            corrective_actions=[],
            artifacts_evaluated=[],
        )
        
        mock_session = MagicMock()
        mock_store.engine.begin.return_value.__enter__.return_value = mock_session
        
        result = mock_store.save_evaluation_report(report)
        
        assert isinstance(result, UUID)
        mock_session.add.assert_called_once()
        mock_session.commit.assert_called_once()

    def test_get_evaluation_reports_by_task(self, mock_store):
        """Test retrieving evaluation reports for a task."""
        report = EvaluationReport(
            task_id="test_task",
            agent_type="code_agent",
            rubric_id=uuid4(),
            overall_score=0.8,
            dimension_scores=[],
            corrective_actions=[],
            artifacts_evaluated=[],
        )
        
        mock_session = MagicMock()
        mock_session.exec.return_value.all.return_value = [report]
        mock_store.engine.begin.return_value.__enter__.return_value = mock_session
        
        results = mock_store.get_evaluation_reports_by_task("test_task")
        
        assert len(results) == 1
        assert results[0] == report

    def test_get_evaluation_history(self, mock_store):
        """Test getting paginated evaluation history."""
        reports = [
            EvaluationReport(
                task_id=f"task_{i}",
                agent_type="code_agent",
                rubric_id=uuid4(),
                overall_score=0.8,
                dimension_scores=[],
                corrective_actions=[],
                artifacts_evaluated=[],
            )
            for i in range(3)
        ]
        
        mock_session = MagicMock()
        mock_session.exec.return_value.all.return_value = reports
        mock_store.engine.begin.return_value.__enter__.return_value = mock_session
        
        results = mock_store.get_evaluation_history(limit=10, offset=0)
        
        assert len(results) == 3

    def test_save_sop_update(self, mock_store):
        """Test saving SOP update."""
        update = SOPUpdate(
            sop_name="test_sop",
            update_type="improvement",
            content="Update content",
            rationale="Test update",
            evaluation_report_id=uuid4(),
        )
        
        mock_session = MagicMock()
        mock_store.engine.begin.return_value.__enter__.return_value = mock_session
        
        result = mock_store.save_sop_update(update)
        
        assert isinstance(result, UUID)
        mock_session.add.assert_called_once()
        mock_session.commit.assert_called_once()

    def test_get_sop_updates(self, mock_store):
        """Test retrieving SOP updates with filtering."""
        updates = [
            SOPUpdate(
                sop_name="test_sop",
                update_type="improvement",
                content="Update content",
                rationale="Test update",
                evaluation_report_id=uuid4(),
            )
        ]
        
        mock_session = MagicMock()
        mock_session.exec.return_value.all.return_value = updates
        mock_store.engine.begin.return_value.__enter__.return_value = mock_session
        
        results = mock_store.get_sop_updates(sop_name="test_sop", applied=False)
        
        assert len(results) == 1
        assert results[0].sop_name == "test_sop"

    def test_get_evaluation_metrics(self, mock_store):
        """Test getting evaluation metrics."""
        reports = [
            EvaluationReport(
                task_id=f"pipeline1:task_{i}",
                agent_type="code_agent",
                rubric_id=uuid4(),
                overall_score=0.7 + (i * 0.1),  # Varying scores
                dimension_scores=[],
                corrective_actions=[],  # No actions for first two
                artifacts_evaluated=[],
            )
            for i in range(3)
        ]
        
        # Add actions to the last report
        reports[2].corrective_actions = [
            CorrectiveAction(
                action_type="test",
                description="test",
                priority="medium",
                parameters={},
            )
        ]
        
        mock_session = MagicMock()
        mock_session.exec.return_value.all.return_value = reports
        mock_store.engine.begin.return_value.__enter__.return_value = mock_session
        
        metrics = mock_store.get_evaluation_metrics(agent_type="code_agent", days=30)
        
        assert metrics["total_evaluations"] == 3
        assert metrics["average_score"] == 0.8  # (0.7 + 0.8 + 0.9) / 3
        assert "pipeline1" in metrics["evaluations_per_pipeline"]
        assert metrics["remediation_count"] == 1
        assert metrics["low_quality_count"] == 0  # All scores >= 0.6

    def test_delete_artifact(self, mock_store):
        """Test deleting artifacts from Redis."""
        result = mock_store.delete_artifact("test_id")
        
        assert result is True
        mock_store.redis_client.delete.assert_called_once_with("artifact:test_id")

    def test_close_connections(self, mock_store):
        """Test closing database connections."""
        mock_store.close()
        
        mock_store.engine.dispose.assert_called_once()
        mock_store.redis_client.close.assert_called_once()