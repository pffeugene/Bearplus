"""Observability for Overseer Agent including metrics and structured logging."""

import logging
import time
from typing import Any, Dict, Optional
from uuid import UUID

import structlog

from metadevdroid.memory import EvaluationReport


class MetricsCollector:
    """Collect and export Prometheus-style metrics for overseer operations."""

    def __init__(self):
        """Initialize metrics collector."""
        self.logger = structlog.get_logger("overseer.metrics")
        
        # Metrics counters
        self.evaluation_count = 0
        self.evaluation_errors = 0
        self.remediation_count = 0
        self.pipeline_evaluations = {}  # pipeline -> count
        self.score_buckets = [0.0, 0.2, 0.4, 0.6, 0.8, 1.0]  # For histogram-like counting
        self.scores_by_bucket = {bucket: 0 for bucket in self.score_buckets}
        
        # Aggregated scores
        self.total_score_sum = 0.0
        self.score_count = 0

    def record_evaluation_start(self, task_id: str, agent_type: str) -> None:
        """Record the start of an evaluation."""
        self.evaluation_count += 1
        self.logger.info(
            "evaluation_started",
            task_id=task_id,
            agent_type=agent_type,
            evaluation_count=self.evaluation_count,
        )

    def record_evaluation_complete(
        self, 
        report: EvaluationReport, 
        evaluation_duration: float
    ) -> None:
        """Record completion of an evaluation."""
        # Update basic metrics
        score = report.overall_score
        self.total_score_sum += score
        self.score_count += 1
        
        # Bucket the score
        for bucket in self.score_buckets:
            if score >= bucket:
                self.scores_by_bucket[bucket] += 1
        
        # Count remediation actions
        self.remediation_count += len(report.corrective_actions)
        
        # Track evaluations per pipeline
        pipeline = report.task_id.split(":")[0] if ":" in report.task_id else "unknown"
        self.pipeline_evaluations[pipeline] = self.pipeline_evaluations.get(pipeline, 0) + 1
        
        # Check for low quality alerts
        if score < 0.6:
            self._trigger_quality_alert(report)
        
        # Log structured completion
        self.logger.info(
            "evaluation_completed",
            evaluation_id=str(report.id),
            task_id=report.task_id,
            agent_type=report.agent_type,
            overall_score=score,
            evaluation_duration=evaluation_duration,
            remediation_count=len(report.corrective_actions),
            pipeline=pipeline,
        )

    def record_evaluation_error(self, task_id: str, error: Exception) -> None:
        """Record an evaluation error."""
        self.evaluation_errors += 1
        self.logger.error(
            "evaluation_failed",
            task_id=task_id,
            error=str(error),
            error_type=type(error).__name__,
            evaluation_errors=self.evaluation_errors,
        )

    def get_metrics_summary(self) -> Dict[str, Any]:
        """Get current metrics summary."""
        avg_score = (self.total_score_sum / self.score_count) if self.score_count > 0 else 0.0
        
        return {
            "evaluation_count": self.evaluation_count,
            "evaluation_errors": self.evaluation_errors,
            "success_rate": (self.evaluation_count - self.evaluation_errors) / max(self.evaluation_count, 1),
            "average_score": avg_score,
            "remediation_count": self.remediation_count,
            "evaluations_per_pipeline": self.pipeline_evaluations.copy(),
            "score_distribution": self.scores_by_bucket.copy(),
            "low_quality_count": self.scores_by_bucket.get(0.4, 0) + self.scores_by_bucket.get(0.2, 0) + self.scores_by_bucket.get(0.0, 0),
        }

    def _trigger_quality_alert(self, report: EvaluationReport) -> None:
        """Trigger alert for sustained low quality scores."""
        # In a real implementation, this would integrate with monitoring systems
        # like Prometheus alerts, PagerDuty, etc.
        
        self.logger.warning(
            "quality_alert",
            evaluation_id=str(report.id),
            task_id=report.task_id,
            agent_type=report.agent_type,
            score=report.overall_score,
            critical_dimensions=[
                ds.dimension_name 
                for ds in report.dimension_scores 
                if ds.score < 0.5
            ],
            alert_type="low_quality",
        )


class StructuredLogger:
    """Enhanced structured logging for overseer operations."""

    def __init__(self):
        """Initialize structured logger."""
        self.logger = structlog.get_logger("overseer")

    def log_evaluation_start(
        self, 
        task_id: str, 
        agent_type: str, 
        artifacts_count: int,
        rubric_name: str
    ) -> None:
        """Log evaluation start with context."""
        self.logger.info(
            "evaluation_started",
            event_type="evaluation_start",
            task_id=task_id,
            agent_type=agent_type,
            artifacts_count=artifacts_count,
            rubric_name=rubric_name,
            timestamp=time.time(),
        )

    def log_evaluation_progress(
        self, 
        task_id: str, 
        dimension_name: str, 
        progress: float
    ) -> None:
        """Log evaluation progress."""
        self.logger.info(
            "evaluation_progress",
            event_type="evaluation_progress",
            task_id=task_id,
            dimension_name=dimension_name,
            progress=progress,
            timestamp=time.time(),
        )

    def log_dimension_score(
        self, 
        task_id: str, 
        dimension_name: str, 
        score: float, 
        reasoning: str
    ) -> None:
        """Log individual dimension scoring."""
        self.logger.info(
            "dimension_scored",
            event_type="dimension_score",
            task_id=task_id,
            dimension_name=dimension_name,
            score=score,
            reasoning_hash=hash(reasoning),  # Avoid logging full reasoning
            timestamp=time.time(),
        )

    def log_corrective_actions(
        self, 
        task_id: str, 
        actions: list, 
        overall_score: float
    ) -> None:
        """Log corrective actions generated."""
        action_types = [action.action_type for action in actions]
        priority_counts = {}
        for action in actions:
            priority_counts[action.priority] = priority_counts.get(action.priority, 0) + 1

        self.logger.info(
            "corrective_actions_generated",
            event_type="corrective_actions",
            task_id=task_id,
            action_count=len(actions),
            action_types=action_types,
            priority_counts=priority_counts,
            overall_score=overall_score,
            timestamp=time.time(),
        )

    def log_sop_update(
        self, 
        sop_name: str, 
        update_type: str, 
        evaluation_id: UUID
    ) -> None:
        """Log SOP updates."""
        self.logger.info(
            "sop_update",
            event_type="sop_update",
            sop_name=sop_name,
            update_type=update_type,
            evaluation_id=str(evaluation_id),
            timestamp=time.time(),
        )

    def log_orchestration_event(
        self, 
        event_type: str, 
        checkpoint: str, 
        agent_types: list,
        success: bool = True
    ) -> None:
        """Log orchestration events."""
        self.logger.info(
            "orchestration_event",
            event_type=f"orchestration_{event_type}",
            checkpoint=checkpoint,
            agent_types=agent_types,
            success=success,
            timestamp=time.time(),
        )


# Global instances
_metrics_collector = MetricsCollector()
_structured_logger = StructuredLogger()


def get_metrics_collector() -> MetricsCollector:
    """Get the global metrics collector instance."""
    return _metrics_collector


def get_structured_logger() -> StructuredLogger:
    """Get the global structured logger instance."""
    return _structured_logger


def configure_structured_logging() -> None:
    """Configure structured logging for the application."""
    structlog.configure(
        processors=[
            structlog.stdlib.filter_by_level,
            structlog.stdlib.add_logger_name,
            structlog.stdlib.add_log_level,
            structlog.stdlib.PositionalArgumentsFormatter(),
            structlog.processors.TimeStamper(fmt="ISO"),
            structlog.processors.StackInfoRenderer(),
            structlog.processors.format_exc_info,
            structlog.processors.UnicodeDecoder(),
            structlog.processors.JSONRenderer()
        ],
        context_class=dict,
        logger_factory=structlog.stdlib.LoggerFactory(),
        wrapper_class=structlog.stdlib.BoundLogger,
        cache_logger_on_first_use=True,
    )


def log_run_id(run_id: str) -> structlog.BoundLogger:
    """Get a logger bound with run ID context."""
    return structlog.get_logger("overseer").bind(run_id=run_id)