"""SQLite storage for test matrix and structured findings."""

import sqlite3
import json
import logging
from datetime import datetime
from typing import Dict, List, Optional, Any
from pathlib import Path


logger = logging.getLogger(__name__)


class SQLiteStorage:
    """SQLite-based storage for test matrix and QA findings."""
    
    def __init__(self, db_path: str = "metadevdroid.db"):
        """Initialize SQLite storage.
        
        Args:
            db_path: Path to SQLite database file
        """
        self.db_path = db_path
        self._init_database()
    
    def _get_connection(self) -> sqlite3.Connection:
        """Get SQLite connection with row factory."""
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn
    
    def _init_database(self) -> None:
        """Initialize database schema."""
        with self._get_connection() as conn:
            # Test matrix table
            conn.execute("""
                CREATE TABLE IF NOT EXISTS test_matrix (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    test_id TEXT UNIQUE NOT NULL,
                    test_name TEXT NOT NULL,
                    test_type TEXT NOT NULL, -- unit, integration, ui
                    module_path TEXT NOT NULL,
                    coverage_level TEXT NOT NULL, -- basic, standard, comprehensive
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    status TEXT DEFAULT 'pending', -- pending, running, passed, failed
                    engineer_artifacts TEXT, -- JSON of related engineer outputs
                    test_plan TEXT, -- JSON of test plan details
                    test_code_snippet TEXT, -- Generated test code
                    bug_reports TEXT, -- JSON of bug reports
                    metadata TEXT -- JSON of additional metadata
                )
            """)
            
            # Test execution results table
            conn.execute("""
                CREATE TABLE IF NOT EXISTS test_execution_results (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    test_id TEXT NOT NULL,
                    execution_id TEXT NOT NULL,
                    executed_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    duration_ms INTEGER,
                    status TEXT NOT NULL, -- passed, failed, error
                    error_message TEXT,
                    stack_trace TEXT,
                    failure_signature TEXT, -- For Chroma embedding
                    artifacts TEXT, -- JSON of execution artifacts
                    FOREIGN KEY (test_id) REFERENCES test_matrix (test_id)
                )
            """)
            
            # Create indexes for performance
            conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_test_matrix_module 
                ON test_matrix (module_path)
            """)
            
            conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_test_matrix_type 
                ON test_matrix (test_type)
            """)
            
            conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_test_execution_test_id 
                ON test_execution_results (test_id)
            """)
            
            conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_test_execution_status 
                ON test_execution_results (status)
            """)
            
            conn.commit()
            logger.info("SQLite database initialized successfully")
    
    def create_test_entry(
        self,
        test_id: str,
        test_name: str,
        test_type: str,
        module_path: str,
        coverage_level: str,
        engineer_artifacts: Optional[Dict[str, Any]] = None,
        test_plan: Optional[Dict[str, Any]] = None,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> bool:
        """Create a new test entry in the matrix.
        
        Args:
            test_id: Unique test identifier
            test_name: Human-readable test name
            test_type: Type of test (unit, integration, ui)
            module_path: Target module path
            coverage_level: Coverage level (basic, standard, comprehensive)
            engineer_artifacts: Related engineer outputs
            test_plan: Test plan details
            metadata: Additional metadata
            
        Returns:
            True if created successfully, False if test_id already exists
        """
        try:
            with self._get_connection() as conn:
                conn.execute("""
                    INSERT INTO test_matrix (
                        test_id, test_name, test_type, module_path, coverage_level,
                        engineer_artifacts, test_plan, metadata
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    test_id,
                    test_name,
                    test_type,
                    module_path,
                    coverage_level,
                    json.dumps(engineer_artifacts) if engineer_artifacts else None,
                    json.dumps(test_plan) if test_plan else None,
                    json.dumps(metadata) if metadata else None,
                ))
                conn.commit()
                logger.info(f"Created test entry: {test_id}")
                return True
        except sqlite3.IntegrityError:
            logger.warning(f"Test entry already exists: {test_id}")
            return False
        except Exception as e:
            logger.error(f"Error creating test entry {test_id}: {e}")
            return False
    
    def update_test_execution(
        self,
        test_id: str,
        execution_id: str,
        status: str,
        duration_ms: Optional[int] = None,
        error_message: Optional[str] = None,
        stack_trace: Optional[str] = None,
        failure_signature: Optional[str] = None,
        artifacts: Optional[Dict[str, Any]] = None,
    ) -> bool:
        """Update test execution results.
        
        Args:
            test_id: Test identifier
            execution_id: Unique execution identifier
            status: Execution status (passed, failed, error)
            duration_ms: Execution duration in milliseconds
            error_message: Error message if failed
            stack_trace: Stack trace if error occurred
            failure_signature: Failure signature for embedding
            artifacts: Execution artifacts
            
        Returns:
            True if updated successfully
        """
        try:
            with self._get_connection() as conn:
                # Update test matrix status
                if status in ['passed', 'failed', 'error']:
                    conn.execute("""
                        UPDATE test_matrix 
                        SET status = ?, updated_at = CURRENT_TIMESTAMP 
                        WHERE test_id = ?
                    """, (status, test_id))
                
                # Insert execution result
                conn.execute("""
                    INSERT INTO test_execution_results (
                        test_id, execution_id, duration_ms, status, 
                        error_message, stack_trace, failure_signature, artifacts
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    test_id,
                    execution_id,
                    duration_ms,
                    status,
                    error_message,
                    stack_trace,
                    failure_signature,
                    json.dumps(artifacts) if artifacts else None,
                ))
                conn.commit()
                logger.info(f"Updated test execution: {test_id} - {status}")
                return True
        except Exception as e:
            logger.error(f"Error updating test execution {test_id}: {e}")
            return False
    
    def update_test_code(
        self,
        test_id: str,
        test_code_snippet: str,
        bug_reports: Optional[List[Dict[str, Any]]] = None,
    ) -> bool:
        """Update test with generated code and bug reports.
        
        Args:
            test_id: Test identifier
            test_code_snippet: Generated test code
            bug_reports: Bug reports if any found
            
        Returns:
            True if updated successfully
        """
        try:
            with self._get_connection() as conn:
                conn.execute("""
                    UPDATE test_matrix 
                    SET test_code_snippet = ?, bug_reports = ?, updated_at = CURRENT_TIMESTAMP
                    WHERE test_id = ?
                """, (
                    test_code_snippet,
                    json.dumps(bug_reports) if bug_reports else None,
                    test_id,
                ))
                conn.commit()
                logger.info(f"Updated test code for: {test_id}")
                return True
        except Exception as e:
            logger.error(f"Error updating test code for {test_id}: {e}")
            return False
    
    def get_test_by_id(self, test_id: str) -> Optional[Dict[str, Any]]:
        """Get test entry by ID.
        
        Args:
            test_id: Test identifier
            
        Returns:
            Test entry as dictionary or None if not found
        """
        try:
            with self._get_connection() as conn:
                cursor = conn.execute("""
                    SELECT * FROM test_matrix WHERE test_id = ?
                """, (test_id,))
                row = cursor.fetchone()
                if row:
                    result = dict(row)
                    # Parse JSON fields
                    for field in ['engineer_artifacts', 'test_plan', 'bug_reports', 'metadata']:
                        if result.get(field):
                            try:
                                result[field] = json.loads(result[field])
                            except json.JSONDecodeError:
                                logger.warning(f"Failed to parse JSON for field {field}")
                    return result
                return None
        except Exception as e:
            logger.error(f"Error getting test {test_id}: {e}")
            return None
    
    def get_tests_by_module(self, module_path: str) -> List[Dict[str, Any]]:
        """Get all tests for a specific module.
        
        Args:
            module_path: Module path to filter by
            
        Returns:
            List of test entries
        """
        try:
            with self._get_connection() as conn:
                cursor = conn.execute("""
                    SELECT * FROM test_matrix WHERE module_path = ? ORDER BY created_at
                """, (module_path,))
                results = []
                for row in cursor.fetchall():
                    result = dict(row)
                    # Parse JSON fields
                    for field in ['engineer_artifacts', 'test_plan', 'bug_reports', 'metadata']:
                        if result.get(field):
                            try:
                                result[field] = json.loads(result[field])
                            except json.JSONDecodeError:
                                logger.warning(f"Failed to parse JSON for field {field}")
                    results.append(result)
                return results
        except Exception as e:
            logger.error(f"Error getting tests for module {module_path}: {e}")
            return []
    
    def get_test_matrix_summary(self) -> Dict[str, Any]:
        """Get summary statistics of the test matrix.
        
        Returns:
            Summary statistics
        """
        try:
            with self._get_connection() as conn:
                # Total tests by type
                cursor = conn.execute("""
                    SELECT test_type, COUNT(*) as count 
                    FROM test_matrix 
                    GROUP BY test_type
                """)
                by_type = {row['test_type']: row['count'] for row in cursor.fetchall()}
                
                # Status distribution
                cursor = conn.execute("""
                    SELECT status, COUNT(*) as count 
                    FROM test_matrix 
                    GROUP BY status
                """)
                by_status = {row['status']: row['count'] for row in cursor.fetchall()}
                
                # Coverage level distribution
                cursor = conn.execute("""
                    SELECT coverage_level, COUNT(*) as count 
                    FROM test_matrix 
                    GROUP BY coverage_level
                """)
                by_coverage = {row['coverage_level']: row['count'] for row in cursor.fetchall()}
                
                # Recent failures
                cursor = conn.execute("""
                    SELECT te.*, tm.test_name, tm.module_path
                    FROM test_execution_results te
                    JOIN test_matrix tm ON te.test_id = tm.test_id
                    WHERE te.status = 'failed'
                    ORDER BY te.executed_at DESC
                    LIMIT 10
                """)
                recent_failures = [dict(row) for row in cursor.fetchall()]
                
                return {
                    'by_type': by_type,
                    'by_status': by_status,
                    'by_coverage': by_coverage,
                    'recent_failures': recent_failures,
                    'total_tests': sum(by_type.values()) if by_type else 0,
                }
        except Exception as e:
            logger.error(f"Error getting test matrix summary: {e}")
            return {}