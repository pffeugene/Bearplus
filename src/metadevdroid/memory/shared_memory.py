"""Shared memory implementation using SQLite and ChromaDB."""

import json
import logging
import sqlite3
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

import chromadb
from chromadb.config import Settings

from ..models.schemas import AgentRunResponse, AgentRunStatus, PRDArtifact

logger = logging.getLogger(__name__)


class SharedMemory:
    """Manages persistent storage for agent runs and artifacts."""

    def __init__(self, db_path: str = "metadevdroid.db", chroma_path: str = "./chroma_data"):
        """Initialize shared memory with SQLite and ChromaDB.

        Args:
            db_path: Path to SQLite database file
            chroma_path: Path to ChromaDB storage directory
        """
        self.db_path = db_path
        self.chroma_path = chroma_path
        self._init_sqlite()
        self._init_chroma()

    def _init_sqlite(self):
        """Initialize SQLite database with required tables."""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()

            cursor.execute("""
                CREATE TABLE IF NOT EXISTS agent_runs (
                    run_id TEXT PRIMARY KEY,
                    agent_type TEXT NOT NULL,
                    status TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    error_message TEXT,
                    metadata TEXT
                )
            """)

            cursor.execute("""
                CREATE TABLE IF NOT EXISTS prd_artifacts (
                    run_id TEXT PRIMARY KEY,
                    project_name TEXT NOT NULL,
                    executive_summary TEXT,
                    target_audience TEXT,
                    market_context TEXT,
                    personas TEXT,
                    requirements TEXT,
                    success_metrics TEXT,
                    technical_constraints TEXT,
                    competitive_analysis TEXT,
                    FOREIGN KEY (run_id) REFERENCES agent_runs (run_id)
                )
            """)

            conn.commit()
            logger.info(f"SQLite database initialized at {self.db_path}")

    def _init_chroma(self):
        """Initialize ChromaDB client and collections."""
        self.chroma_client = chromadb.PersistentClient(path=self.chroma_path)

        try:
            self.prd_collection = self.chroma_client.get_collection("prd_artifacts")
        except Exception:
            self.prd_collection = self.chroma_client.create_collection(
                name="prd_artifacts",
                metadata={"description": "PRD artifacts from Product Owner agent"},
            )

        logger.info(f"ChromaDB initialized at {self.chroma_path}")

    def create_run(self, agent_type: str, metadata: Optional[Dict[str, Any]] = None) -> str:
        """Create a new agent run record.

        Args:
            agent_type: Type of agent (e.g., 'product_owner')
            metadata: Additional metadata for the run

        Returns:
            run_id: Unique identifier for the run
        """
        run_id = str(uuid.uuid4())
        now = datetime.now(datetime.UTC).isoformat() if hasattr(datetime, 'UTC') else datetime.utcnow().isoformat()

        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute(
                """
                INSERT INTO agent_runs 
                (run_id, agent_type, status, created_at, updated_at, metadata)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    run_id,
                    agent_type,
                    AgentRunStatus.PENDING.value,
                    now,
                    now,
                    json.dumps(metadata or {}),
                ),
            )
            conn.commit()

        logger.info(f"Created agent run {run_id} for agent type {agent_type}")
        return run_id

    def update_run_status(
        self, run_id: str, status: AgentRunStatus, error_message: Optional[str] = None
    ):
        """Update the status of an agent run.

        Args:
            run_id: Run identifier
            status: New status
            error_message: Error message if status is FAILED
        """
        now = datetime.now(datetime.UTC).isoformat() if hasattr(datetime, 'UTC') else datetime.utcnow().isoformat()

        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute(
                """
                UPDATE agent_runs 
                SET status = ?, updated_at = ?, error_message = ?
                WHERE run_id = ?
                """,
                (status.value, now, error_message, run_id),
            )
            conn.commit()

        logger.info(f"Updated run {run_id} status to {status.value}")

    def store_prd_artifact(self, run_id: str, prd: PRDArtifact):
        """Store PRD artifact in SQLite and ChromaDB.

        Args:
            run_id: Run identifier
            prd: PRD artifact to store
        """
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute(
                """
                INSERT OR REPLACE INTO prd_artifacts 
                (run_id, project_name, executive_summary, target_audience, 
                 market_context, personas, requirements, success_metrics,
                 technical_constraints, competitive_analysis)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    run_id,
                    prd.project_name,
                    prd.executive_summary,
                    prd.target_audience,
                    prd.market_context,
                    json.dumps([p.model_dump() for p in prd.personas]),
                    json.dumps([r.model_dump() for r in prd.requirements]),
                    json.dumps([m.model_dump() for m in prd.success_metrics]),
                    prd.technical_constraints,
                    prd.competitive_analysis,
                ),
            )
            conn.commit()

        combined_text = f"{prd.project_name}\n{prd.executive_summary}\n{prd.target_audience}\n{prd.market_context}"
        self.prd_collection.add(
            documents=[combined_text], ids=[run_id], metadatas=[{"run_id": run_id}]
        )

        logger.info(f"Stored PRD artifact for run {run_id}")

    def get_run(self, run_id: str) -> Optional[AgentRunResponse]:
        """Retrieve an agent run with its artifacts.

        Args:
            run_id: Run identifier

        Returns:
            AgentRunResponse or None if not found
        """
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()

            cursor.execute(
                """
                SELECT * FROM agent_runs WHERE run_id = ?
                """,
                (run_id,),
            )
            run_row = cursor.fetchone()

            if not run_row:
                return None

            cursor.execute(
                """
                SELECT * FROM prd_artifacts WHERE run_id = ?
                """,
                (run_id,),
            )
            prd_row = cursor.fetchone()

            prd_artifact = None
            if prd_row:
                prd_artifact = PRDArtifact(
                    project_name=prd_row["project_name"],
                    executive_summary=prd_row["executive_summary"],
                    target_audience=prd_row["target_audience"],
                    market_context=prd_row["market_context"],
                    personas=json.loads(prd_row["personas"])
                    if prd_row["personas"]
                    else [],
                    requirements=json.loads(prd_row["requirements"])
                    if prd_row["requirements"]
                    else [],
                    success_metrics=json.loads(prd_row["success_metrics"])
                    if prd_row["success_metrics"]
                    else [],
                    technical_constraints=prd_row["technical_constraints"],
                    competitive_analysis=prd_row["competitive_analysis"],
                )

            return AgentRunResponse(
                run_id=run_row["run_id"],
                status=AgentRunStatus(run_row["status"]),
                created_at=datetime.fromisoformat(run_row["created_at"]),
                updated_at=datetime.fromisoformat(run_row["updated_at"]),
                prd_artifact=prd_artifact,
                error_message=run_row["error_message"],
                metadata=json.loads(run_row["metadata"]) if run_row["metadata"] else {},
            )

    def list_runs(
        self, agent_type: Optional[str] = None, limit: int = 100
    ) -> List[AgentRunResponse]:
        """List agent runs.

        Args:
            agent_type: Filter by agent type
            limit: Maximum number of runs to return

        Returns:
            List of AgentRunResponse objects
        """
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()

            if agent_type:
                cursor.execute(
                    """
                    SELECT * FROM agent_runs 
                    WHERE agent_type = ?
                    ORDER BY created_at DESC 
                    LIMIT ?
                    """,
                    (agent_type, limit),
                )
            else:
                cursor.execute(
                    """
                    SELECT * FROM agent_runs 
                    ORDER BY created_at DESC 
                    LIMIT ?
                    """,
                    (limit,),
                )

            rows = cursor.fetchall()
            return [
                AgentRunResponse(
                    run_id=row["run_id"],
                    status=AgentRunStatus(row["status"]),
                    created_at=datetime.fromisoformat(row["created_at"]),
                    updated_at=datetime.fromisoformat(row["updated_at"]),
                    error_message=row["error_message"],
                    metadata=json.loads(row["metadata"]) if row["metadata"] else {},
                )
                for row in rows
            ]

    def search_prds(self, query: str, n_results: int = 5) -> List[Dict[str, Any]]:
        """Search PRD artifacts using semantic search.

        Args:
            query: Search query
            n_results: Number of results to return

        Returns:
            List of matching PRD metadata
        """
        results = self.prd_collection.query(query_texts=[query], n_results=n_results)

        return [
            {"run_id": meta["run_id"], "distance": dist}
            for meta, dist in zip(results["metadatas"][0], results["distances"][0])
        ]
