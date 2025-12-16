"""Shared memory system integrating SQLite, ChromaDB, and Redis for QA operations."""

import asyncio
import logging
from datetime import datetime
from typing import Dict, List, Optional, Any, Union
from dataclasses import asdict

from .sqlite_storage import SQLiteStorage
from .chroma_storage import ChromaStorage
from .redis_storage import RedisStorage, AlertPriority


logger = logging.getLogger(__name__)


class SharedMemory:
    """Unified memory system for QA operations."""
    
    def __init__(
        self,
        sqlite_path: str = "metadevdroid.db",
        chroma_persist_dir: str = "./chroma_db",
        redis_url: str = "redis://localhost:6379/0",
    ):
        """Initialize shared memory system.
        
        Args:
            sqlite_path: SQLite database path
            chroma_persist_dir: ChromaDB persistence directory
            redis_url: Redis connection URL
        """
        self.sqlite = SQLiteStorage(sqlite_path)
        self.chroma = ChromaStorage(persist_directory=chroma_persist_dir)
        self.redis = RedisStorage(redis_url)
        
        logger.info("Shared memory system initialized")
    
    async def store_qa_test_plan(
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
        """Store a QA test plan across all storage systems.
        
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
            True if stored successfully across all systems
        """
        try:
            # Store in SQLite test matrix
            sqlite_success = self.sqlite.create_test_entry(
                test_id=test_id,
                test_name=test_name,
                test_type=test_type,
                module_path=module_path,
                coverage_level=coverage_level,
                engineer_artifacts=engineer_artifacts,
                test_plan=test_plan,
                metadata=metadata,
            )
            
            if not sqlite_success:
                logger.error(f"Failed to store test plan in SQLite: {test_id}")
                return False
            
            # Add test embedding for similarity search
            test_code_preview = ""
            if test_plan and test_plan.get('test_cases'):
                test_code_preview = str(test_plan['test_cases'][:3])  # First 3 test cases
            
            self.chroma.add_test_embedding(
                test_id=test_id,
                test_code=test_code_preview,
                module_path=module_path,
                test_type=test_type,
                metadata={
                    'test_name': test_name,
                    'coverage_level': coverage_level,
                    'created_at': datetime.utcnow().isoformat(),
                }
            )
            
            logger.info(f"Stored QA test plan: {test_id}")
            return True
            
        except Exception as e:
            logger.error(f"Error storing QA test plan {test_id}: {e}")
            return False
    
    async def update_test_execution_with_failures(
        self,
        test_id: str,
        execution_id: str,
        status: str,
        duration_ms: Optional[int] = None,
        error_message: Optional[str] = None,
        stack_trace: Optional[str] = None,
        failure_details: Optional[Dict[str, Any]] = None,
    ) -> bool:
        """Update test execution and store failure signatures.
        
        Args:
            test_id: Test identifier
            execution_id: Execution identifier
            status: Execution status
            duration_ms: Execution duration
            error_message: Error message if failed
            stack_trace: Stack trace if error occurred
            failure_details: Additional failure details
            
        Returns:
            True if updated successfully
        """
        try:
            # Update SQLite with execution results
            self.sqlite.update_test_execution(
                test_id=test_id,
                execution_id=execution_id,
                status=status,
                duration_ms=duration_ms,
                error_message=error_message,
                stack_trace=stack_trace,
                failure_signature=failure_details.get('signature') if failure_details else None,
                artifacts=failure_details,
            )
            
            # Store failure signature in ChromaDB if test failed
            if status == 'failed' and (error_message or stack_trace):
                failure_id = f"{test_id}_{execution_id}"
                signature_text = f"{error_message}\n{stack_trace}" if stack_trace else error_message or ""
                
                # Get test metadata for context
                test_entry = self.sqlite.get_test_by_id(test_id)
                metadata = {
                    'test_name': test_entry.get('test_name') if test_entry else '',
                    'module_path': test_entry.get('module_path') if test_entry else '',
                    'test_type': test_entry.get('test_type') if test_entry else '',
                    'error_type': failure_details.get('error_type') if failure_details else '',
                    'timestamp': datetime.utcnow().isoformat(),
                }
                
                self.chroma.add_failure_signature(
                    failure_id=failure_id,
                    signature_text=signature_text,
                    metadata=metadata,
                )
            
            # Send notifications via Redis
            priority = AlertPriority.CRITICAL if status == 'failed' else AlertPriority.LOW
            alert_id = f"{test_id}_{execution_id}"
            
            if status == 'failed':
                await self.redis.add_alert(
                    alert_id=alert_id,
                    alert_type='test_failure',
                    title=f'Test Failure: {test_id}',
                    message=f'Test {test_id} failed: {error_message or "Unknown error"}',
                    priority=priority,
                    metadata={
                        'test_id': test_id,
                        'execution_id': execution_id,
                        'duration_ms': duration_ms,
                        'failure_details': failure_details,
                    },
                )
            
            # Add execution notification
            await self.redis.add_test_execution_notification(
                test_id=test_id,
                execution_id=execution_id,
                status=status,
                duration_ms=duration_ms,
                metadata=failure_details,
            )
            
            logger.info(f"Updated test execution with failures: {test_id} - {status}")
            return True
            
        except Exception as e:
            logger.error(f"Error updating test execution with failures: {e}")
            return False
    
    async def find_similar_test_failures(
        self,
        failure_query: str,
        module_path: Optional[str] = None,
        test_type: Optional[str] = None,
        limit: int = 5,
    ) -> List[Dict[str, Any]]:
        """Find similar test failures across all modules.
        
        Args:
            failure_query: Text to search for similar failures
            module_path: Optional module path filter
            test_type: Optional test type filter
            limit: Maximum number of similar failures to return
            
        Returns:
            List of similar failures with details
        """
        try:
            similar_failures = self.chroma.search_similar_failures(
                query_text=failure_query,
                n_results=limit,
                filter_metadata={
                    'module_path': module_path,
                    'test_type': test_type,
                } if module_path or test_type else None,
            )
            
            # Enrich with execution history from Redis
            enriched_failures = []
            for failure in similar_failures:
                failure_id = failure.get('id', '')
                if failure_id and '_' in failure_id:
                    test_id, execution_id = failure_id.split('_', 1)
                    
                    # Get execution history
                    history = await self.redis.get_test_execution_history(test_id, limit=5)
                    recent_failures = [h for h in history if h.get('status') == 'failed']
                    
                    failure['execution_history'] = history
                    failure['recent_failures'] = recent_failures
                    failure['test_entry'] = self.sqlite.get_test_by_id(test_id)
                
                enriched_failures.append(failure)
            
            logger.info(f"Found {len(enriched_failures)} similar test failures")
            return enriched_failures
            
        except Exception as e:
            logger.error(f"Error finding similar test failures: {e}")
            return []
    
    async def generate_test_matrix_report(self) -> Dict[str, Any]:
        """Generate comprehensive test matrix report.
        
        Returns:
            Comprehensive test matrix report
        """
        try:
            # Get SQLite summary
            sqlite_summary = self.sqlite.get_test_matrix_summary()
            
            # Get ChromaDB stats
            chroma_stats = self.chroma.get_collection_stats()
            
            # Get Redis alert stats
            alert_stats = await self.redis.get_alert_stats()
            
            # Combine all statistics
            report = {
                'timestamp': datetime.utcnow().isoformat(),
                'test_matrix': sqlite_summary,
                'embeddings': chroma_stats,
                'alerts': alert_stats,
                'storage_systems': {
                    'sqlite': 'healthy',
                    'chroma': 'healthy' if chroma_stats else 'error',
                    'redis': 'healthy',
                }
            }
            
            # Add failure pattern analysis
            if sqlite_summary.get('recent_failures'):
                failure_modules = {}
                for failure in sqlite_summary['recent_failures']:
                    module = failure.get('module_path', 'unknown')
                    if module not in failure_modules:
                        failure_modules[module] = 0
                    failure_modules[module] += 1
                
                report['failure_analysis'] = {
                    'modules_with_failures': failure_modules,
                    'most_problematic_modules': sorted(
                        failure_modules.items(), key=lambda x: x[1], reverse=True
                    )[:5],
                }
            
            logger.info("Generated comprehensive test matrix report")
            return report
            
        except Exception as e:
            logger.error(f"Error generating test matrix report: {e}")
            return {}
    
    async def get_recent_alerts(
        self,
        priority: Optional[AlertPriority] = None,
        limit: int = 20,
    ) -> List[Dict[str, Any]]:
        """Get recent alerts from Redis storage.
        
        Args:
            priority: Optional priority filter
            limit: Maximum number of alerts to return
            
        Returns:
            List of recent alerts
        """
        try:
            alerts = await self.redis.get_active_alerts(priority=priority, limit=limit)
            
            # Enrich with test matrix data
            enriched_alerts = []
            for alert in alerts:
                metadata = alert.get('metadata', {})
                test_id = metadata.get('test_id')
                
                if test_id:
                    test_entry = self.sqlite.get_test_by_id(test_id)
                    alert['test_entry'] = test_entry
                
                enriched_alerts.append(alert)
            
            logger.info(f"Retrieved {len(enriched_alerts)} recent alerts")
            return enriched_alerts
            
        except Exception as e:
            logger.error(f"Error getting recent alerts: {e}")
            return []
    
    async def cleanup_expired_data(self) -> Dict[str, int]:
        """Clean up expired data across all storage systems.
        
        Returns:
            Cleanup statistics
        """
        try:
            stats = {
                'redis_alerts_cleaned': await self.redis.cleanup_expired_alerts(),
            }
            
            # Note: SQLite and ChromaDB cleanup would be implemented based on
            # specific retention policies
            
            logger.info(f"Cleaned up expired data: {stats}")
            return stats
            
        except Exception as e:
            logger.error(f"Error cleaning up expired data: {e}")
            return {}
    
    def get_test_entry(self, test_id: str) -> Optional[Dict[str, Any]]:
        """Get test entry from SQLite storage.
        
        Args:
            test_id: Test identifier
            
        Returns:
            Test entry or None if not found
        """
        return self.sqlite.get_test_by_id(test_id)
    
    def get_tests_by_module(self, module_path: str) -> List[Dict[str, Any]]:
        """Get tests for a specific module from SQLite storage.
        
        Args:
            module_path: Module path to filter by
            
        Returns:
            List of test entries
        """
        return self.sqlite.get_tests_by_module(module_path)
    
    def update_test_code(self, test_id: str, test_code: str, bug_reports: Optional[List[Dict[str, Any]]] = None) -> bool:
        """Update test with generated code.
        
        Args:
            test_id: Test identifier
            test_code: Generated test code
            bug_reports: Bug reports if any found
            
        Returns:
            True if updated successfully
        """
        return self.sqlite.update_test_code(test_id, test_code, bug_reports)