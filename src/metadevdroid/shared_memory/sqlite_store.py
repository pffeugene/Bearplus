"""SQLite store for structured reports and analysis data."""

import json
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional


class SQLiteStore:
    """SQLite-based store for structured analysis reports."""
    
    def __init__(self, db_path: str = "data/metadevdroid.db"):
        """Initialize SQLite store.
        
        Args:
            db_path: Path to SQLite database file
        """
        self.db_path = db_path
        Path(db_path).parent.mkdir(parents=True, exist_ok=True)
        self._init_db()
    
    def _init_db(self) -> None:
        """Initialize database schema."""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            
            # Create analysis reports table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS analysis_reports (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    analysis_id TEXT UNIQUE NOT NULL,
                    agent_id TEXT NOT NULL,
                    agent_name TEXT NOT NULL,
                    target_domain TEXT NOT NULL,
                    report_type TEXT NOT NULL,
                    report_data TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    metadata TEXT
                )
            """)
            
            # Create index for faster lookups
            cursor.execute("""
                CREATE INDEX IF NOT EXISTS idx_analysis_id 
                ON analysis_reports(analysis_id)
            """)
            
            cursor.execute("""
                CREATE INDEX IF NOT EXISTS idx_agent_id 
                ON analysis_reports(agent_id)
            """)
            
            cursor.execute("""
                CREATE INDEX IF NOT EXISTS idx_target_domain 
                ON analysis_reports(target_domain)
            """)
            
            conn.commit()
    
    def store_report(
        self,
        analysis_id: str,
        agent_id: str,
        agent_name: str,
        target_domain: str,
        report_type: str,
        report_data: Dict[str, Any],
        metadata: Optional[Dict[str, Any]] = None,
    ) -> bool:
        """Store an analysis report.
        
        Args:
            analysis_id: Unique analysis identifier
            agent_id: Agent that generated the report
            agent_name: Name of the agent
            target_domain: Domain that was analyzed
            report_type: Type of report (e.g., "market_trends", "competitor_analysis")
            report_data: Report data as dictionary
            metadata: Additional metadata
            
        Returns:
            True if successful, False otherwise
        """
        try:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.cursor()
                cursor.execute("""
                    INSERT OR REPLACE INTO analysis_reports 
                    (analysis_id, agent_id, agent_name, target_domain, report_type, 
                     report_data, created_at, metadata)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    analysis_id,
                    agent_id,
                    agent_name,
                    target_domain,
                    report_type,
                    json.dumps(report_data),
                    datetime.utcnow().isoformat(),
                    json.dumps(metadata) if metadata else None,
                ))
                conn.commit()
            return True
        except Exception as e:
            print(f"Error storing report: {e}")
            return False
    
    def get_report(self, analysis_id: str) -> Optional[Dict[str, Any]]:
        """Retrieve a report by analysis ID.
        
        Args:
            analysis_id: Analysis identifier
            
        Returns:
            Report data or None if not found
        """
        try:
            with sqlite3.connect(self.db_path) as conn:
                conn.row_factory = sqlite3.Row
                cursor = conn.cursor()
                cursor.execute("""
                    SELECT * FROM analysis_reports WHERE analysis_id = ?
                """, (analysis_id,))
                row = cursor.fetchone()
                
                if row:
                    return {
                        "id": row["id"],
                        "analysis_id": row["analysis_id"],
                        "agent_id": row["agent_id"],
                        "agent_name": row["agent_name"],
                        "target_domain": row["target_domain"],
                        "report_type": row["report_type"],
                        "report_data": json.loads(row["report_data"]),
                        "created_at": row["created_at"],
                        "metadata": json.loads(row["metadata"]) if row["metadata"] else None,
                    }
            return None
        except Exception as e:
            print(f"Error retrieving report: {e}")
            return None
    
    def list_reports(
        self,
        agent_id: Optional[str] = None,
        target_domain: Optional[str] = None,
        report_type: Optional[str] = None,
        limit: int = 100,
    ) -> List[Dict[str, Any]]:
        """List reports with optional filters.
        
        Args:
            agent_id: Filter by agent ID
            target_domain: Filter by target domain
            report_type: Filter by report type
            limit: Maximum number of reports to return
            
        Returns:
            List of report summaries
        """
        try:
            query = "SELECT * FROM analysis_reports WHERE 1=1"
            params = []
            
            if agent_id:
                query += " AND agent_id = ?"
                params.append(agent_id)
            
            if target_domain:
                query += " AND target_domain = ?"
                params.append(target_domain)
            
            if report_type:
                query += " AND report_type = ?"
                params.append(report_type)
            
            query += " ORDER BY created_at DESC LIMIT ?"
            params.append(limit)
            
            with sqlite3.connect(self.db_path) as conn:
                conn.row_factory = sqlite3.Row
                cursor = conn.cursor()
                cursor.execute(query, params)
                rows = cursor.fetchall()
                
                return [
                    {
                        "id": row["id"],
                        "analysis_id": row["analysis_id"],
                        "agent_id": row["agent_id"],
                        "agent_name": row["agent_name"],
                        "target_domain": row["target_domain"],
                        "report_type": row["report_type"],
                        "created_at": row["created_at"],
                    }
                    for row in rows
                ]
        except Exception as e:
            print(f"Error listing reports: {e}")
            return []
