"""SharedMemory implementation for storing evaluation data and artifacts."""

import json
import logging
from typing import Any, Dict, List, Optional, Union
from uuid import UUID, uuid4

import redis
from sqlmodel import SQLModel, Session, create_engine, select

from metadevdroid.memory.schemas import (
    CorrectiveAction,
    EvaluationReport,
    EvaluationRubric,
    RunMetadata,
    SOPUpdate,
)

logger = logging.getLogger(__name__)


class SharedMemoryStore:
    """Redis + SQLAlchemy storage for evaluation data and artifacts."""

    def __init__(self, redis_url: str, database_url: str):
        """Initialize storage with Redis and database connections."""
        self.redis_client = redis.from_url(redis_url, decode_responses=True)
        self.engine = create_engine(database_url)
        self._init_database()

    def _init_database(self) -> None:
        """Initialize database tables."""
        SQLModel.metadata.create_all(self.engine)

    # Evaluation Rubric Management
    def save_evaluation_rubric(self, rubric: EvaluationRubric) -> UUID:
        """Save an evaluation rubric."""
        with Session(self.engine) as session:
            session.add(rubric)
            session.commit()
            session.refresh(rubric)
            logger.info(f"Saved evaluation rubric {rubric.id}")
            return rubric.id

    def get_evaluation_rubric(self, rubric_id: UUID) -> Optional[EvaluationRubric]:
        """Get an evaluation rubric by ID."""
        with Session(self.engine) as session:
            statement = select(EvaluationRubric).where(
                EvaluationRubric.id == rubric_id
            )
            result = session.exec(statement).first()
            return result

    def get_evaluation_rubrics(self, limit: int = 100) -> List[EvaluationRubric]:
        """Get all evaluation rubrics."""
        with Session(self.engine) as session:
            statement = select(EvaluationRubric).limit(limit)
            results = session.exec(statement).all()
            return list(results)

    # Run Metadata Management
    def save_run_metadata(self, metadata: RunMetadata) -> UUID:
        """Save run metadata."""
        with Session(self.engine) as session:
            session.add(metadata)
            session.commit()
            session.refresh(metadata)
            logger.info(f"Saved run metadata {metadata.id} for task {metadata.task_id}")
            return metadata.id

    def get_run_metadata(self, task_id: str) -> Optional[RunMetadata]:
        """Get run metadata by task ID."""
        with Session(self.engine) as session:
            statement = select(RunMetadata).where(RunMetadata.task_id == task_id)
            result = session.exec(statement).first()
            return result

    def get_recent_runs(self, agent_type: Optional[str] = None, limit: int = 50) -> List[RunMetadata]:
        """Get recent run metadata."""
        with Session(self.engine) as session:
            statement = select(RunMetadata)
            if agent_type:
                statement = statement.where(RunMetadata.agent_type == agent_type)
            statement = statement.order_by(RunMetadata.created_at.desc()).limit(limit)
            results = session.exec(statement).all()
            return list(results)

    # Evaluation Reports Management
    def save_evaluation_report(self, report: EvaluationReport) -> UUID:
        """Save an evaluation report."""
        with Session(self.engine) as session:
            session.add(report)
            session.commit()
            session.refresh(report)
            logger.info(f"Saved evaluation report {report.id} for task {report.task_id}")
            return report.id

    def get_evaluation_report(self, report_id: UUID) -> Optional[EvaluationReport]:
        """Get evaluation report by ID."""
        with Session(self.engine) as session:
            statement = select(EvaluationReport).where(EvaluationReport.id == report_id)
            result = session.exec(statement).first()
            return result

    def get_evaluation_reports_by_task(self, task_id: str) -> List[EvaluationReport]:
        """Get all evaluation reports for a task."""
        with Session(self.engine) as session:
            statement = select(EvaluationReport).where(
                EvaluationReport.task_id == task_id
            )
            results = session.exec(statement).all()
            return list(results)

    def get_evaluation_history(self, agent_type: Optional[str] = None, limit: int = 100, offset: int = 0) -> List[EvaluationReport]:
        """Get paginated evaluation history."""
        with Session(self.engine) as session:
            statement = select(EvaluationReport)
            if agent_type:
                statement = statement.where(EvaluationReport.agent_type == agent_type)
            statement = statement.order_by(EvaluationReport.created_at.desc()).offset(offset).limit(limit)
            results = session.exec(statement).all()
            return list(results)

    # SOP Updates Management
    def save_sop_update(self, update: SOPUpdate) -> UUID:
        """Save an SOP update."""
        with Session(self.engine) as session:
            session.add(update)
            session.commit()
            session.refresh(update)
            logger.info(f"Saved SOP update {update.id}")
            return update.id

    def get_sop_updates(self, sop_name: Optional[str] = None, applied: Optional[bool] = None) -> List[SOPUpdate]:
        """Get SOP updates with optional filtering."""
        with Session(self.engine) as session:
            statement = select(SOPUpdate)
            if sop_name:
                statement = statement.where(SOPUpdate.sop_name == sop_name)
            if applied is not None:
                statement = statement.where(SOPUpdate.applied == applied)
            statement = statement.order_by(SOPUpdate.created_at.desc())
            results = session.exec(statement).all()
            return list(results)

    # Artifact Storage (Redis-based for quick access)
    def store_artifact(self, artifact_id: str, artifact_data: Dict[str, Any], ttl: int = 3600) -> bool:
        """Store an artifact in Redis with TTL."""
        try:
            key = f"artifact:{artifact_id}"
            serialized = json.dumps(artifact_data, default=str)
            self.redis_client.setex(key, ttl, serialized)
            logger.debug(f"Stored artifact {artifact_id} with TTL {ttl}s")
            return True
        except Exception as e:
            logger.error(f"Failed to store artifact {artifact_id}: {e}")
            return False

    def get_artifact(self, artifact_id: str) -> Optional[Dict[str, Any]]:
        """Retrieve an artifact from Redis."""
        try:
            key = f"artifact:{artifact_id}"
            data = self.redis_client.get(key)
            if data:
                artifact = json.loads(data)
                logger.debug(f"Retrieved artifact {artifact_id}")
                return artifact
            return None
        except Exception as e:
            logger.error(f"Failed to retrieve artifact {artifact_id}: {e}")
            return None

    def delete_artifact(self, artifact_id: str) -> bool:
        """Delete an artifact from Redis."""
        try:
            key = f"artifact:{artifact_id}"
            self.redis_client.delete(key)
            logger.debug(f"Deleted artifact {artifact_id}")
            return True
        except Exception as e:
            logger.error(f"Failed to delete artifact {artifact_id}: {e}")
            return False

    # Metrics and Analytics
    def get_evaluation_metrics(self, agent_type: Optional[str] = None, days: int = 30) -> Dict[str, Any]:
        """Get evaluation metrics for the specified period."""
        with Session(self.engine) as session:
            # This would typically use date filtering, but for simplicity using all data
            statement = select(EvaluationReport)
            if agent_type:
                statement = statement.where(EvaluationReport.agent_type == agent_type)
            
            reports = session.exec(statement).all()
            
            if not reports:
                return {
                    "total_evaluations": 0,
                    "average_score": 0.0,
                    "evaluations_per_pipeline": {},
                    "remediation_count": 0,
                }

            total_evaluations = len(reports)
            average_score = sum(r.overall_score for r in reports) / total_evaluations
            
            # Count evaluations per pipeline (task_id prefix)
            evaluations_per_pipeline = {}
            remediation_count = 0
            
            for report in reports:
                pipeline = report.task_id.split(":")[0] if ":" in report.task_id else "unknown"
                evaluations_per_pipeline[pipeline] = evaluations_per_pipeline.get(pipeline, 0) + 1
                if report.corrective_actions:
                    remediation_count += len(report.corrective_actions)

            return {
                "total_evaluations": total_evaluations,
                "average_score": round(average_score, 3),
                "evaluations_per_pipeline": evaluations_per_pipeline,
                "remediation_count": remediation_count,
                "low_quality_count": len([r for r in reports if r.overall_score < 0.6]),
            }

    def close(self) -> None:
        """Close database connections."""
        self.engine.dispose()
        self.redis_client.close()


# Global shared memory instance
_shared_memory: Optional[SharedMemoryStore] = None


def get_shared_memory() -> SharedMemoryStore:
    """Get the global shared memory instance."""
    global _shared_memory
    if _shared_memory is None:
        from metadevdroid.config import get_settings
        
        settings = get_settings()
        _shared_memory = SharedMemoryStore(
            redis_url=settings.redis_url,
            database_url=settings.database_url,
        )
    return _shared_memory