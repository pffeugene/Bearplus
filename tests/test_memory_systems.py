"""Tests for memory storage systems."""

import pytest
import tempfile
import os
import json
from unittest.mock import Mock, AsyncMock, patch
from datetime import datetime

from src.metadevdroid.memory.sqlite_storage import SQLiteStorage
from src.metadevdroid.memory.chroma_storage import ChromaStorage
from src.metadevdroid.memory.redis_storage import RedisStorage, AlertPriority
from src.metadevdroid.memory.shared_memory import SharedMemory


class TestSQLiteStorage:
    """Test suite for SQLite storage."""
    
    @pytest.fixture
    def temp_db_path(self):
        """Create temporary database path."""
        with tempfile.NamedTemporaryFile(delete=False, suffix='.db') as tmp:
            yield tmp.name
        # Cleanup
        if os.path.exists(tmp.name):
            os.unlink(tmp.name)
    
    @pytest.fixture
    def sqlite_storage(self, temp_db_path):
        """Create SQLite storage instance."""
        return SQLiteStorage(temp_db_path)
    
    def test_initialization(self, sqlite_storage, temp_db_path):
        """Test SQLite storage initialization."""
        assert sqlite_storage.db_path == temp_db_path
        assert os.path.exists(temp_db_path)
    
    def test_create_test_entry(self, sqlite_storage):
        """Test creating test entries."""
        test_id = "test_123"
        success = sqlite_storage.create_test_entry(
            test_id=test_id,
            test_name="Test Example",
            test_type="unit",
            module_path="src/test_module",
            coverage_level="standard",
            engineer_artifacts={"code": "sample_code"},
            test_plan={"test_cases": ["case1", "case2"]},
            metadata={"priority": "high"}
        )
        
        assert success is True
        
        # Verify entry was created
        entry = sqlite_storage.get_test_by_id(test_id)
        assert entry is not None
        assert entry['test_id'] == test_id
        assert entry['test_name'] == "Test Example"
        assert entry['test_type'] == "unit"
        assert entry['module_path'] == "src/test_module"
        assert entry['coverage_level'] == "standard"
    
    def test_create_duplicate_entry(self, sqlite_storage):
        """Test handling duplicate test entries."""
        test_id = "duplicate_test"
        
        # Create first entry
        success1 = sqlite_storage.create_test_entry(
            test_id=test_id,
            test_name="First Test",
            test_type="unit",
            module_path="src/module",
            coverage_level="basic"
        )
        
        # Try to create duplicate
        success2 = sqlite_storage.create_test_entry(
            test_id=test_id,
            test_name="Second Test",
            test_type="integration",
            module_path="src/module2",
            coverage_level="comprehensive"
        )
        
        assert success1 is True
        assert success2 is False
        
        # Verify only first entry exists
        entry = sqlite_storage.get_test_by_id(test_id)
        assert entry['test_name'] == "First Test"
    
    def test_update_test_execution(self, sqlite_storage):
        """Test updating test execution results."""
        test_id = "exec_test"
        
        # Create test entry first
        sqlite_storage.create_test_entry(
            test_id=test_id,
            test_name="Execution Test",
            test_type="unit",
            module_path="src/module",
            coverage_level="standard"
        )
        
        # Update execution
        execution_id = "exec_123"
        success = sqlite_storage.update_test_execution(
            test_id=test_id,
            execution_id=execution_id,
            status="failed",
            duration_ms=1500,
            error_message="Assertion failed",
            stack_trace="Traceback...\nAssertionError",
            failure_signature="assertion_failure",
            artifacts={"coverage": 85.5}
        )
        
        assert success is True
        
        # Verify execution was recorded
        entry = sqlite_storage.get_test_by_id(test_id)
        assert entry['status'] == "failed"
    
    def test_update_test_code(self, sqlite_storage):
        """Test updating test with generated code."""
        test_id = "code_test"
        
        # Create test entry
        sqlite_storage.create_test_entry(
            test_id=test_id,
            test_name="Code Test",
            test_type="unit",
            module_path="src/module",
            coverage_level="standard"
        )
        
        # Update with code
        code_snippet = "def test_example():\n    assert True"
        bug_reports = [{"bug_id": "bug1", "severity": "medium"}]
        
        success = sqlite_storage.update_test_code(test_id, code_snippet, bug_reports)
        assert success is True
        
        # Verify code was stored
        entry = sqlite_storage.get_test_by_id(test_id)
        assert entry['test_code_snippet'] == code_snippet
        assert len(entry['bug_reports']) == 1
    
    def test_get_tests_by_module(self, sqlite_storage):
        """Test getting tests by module."""
        # Create multiple tests for same module
        for i in range(3):
            sqlite_storage.create_test_entry(
                test_id=f"module_test_{i}",
                test_name=f"Module Test {i}",
                test_type="unit",
                module_path="src/same_module",
                coverage_level="standard"
            )
        
        # Create test for different module
        sqlite_storage.create_test_entry(
            test_id="other_test",
            test_name="Other Test",
            test_type="unit",
            module_path="src/other_module",
            coverage_level="basic"
        )
        
        # Get tests for same module
        tests = sqlite_storage.get_tests_by_module("src/same_module")
        assert len(tests) == 3
        
        for test in tests:
            assert test['module_path'] == "src/same_module"
    
    def test_get_test_matrix_summary(self, sqlite_storage):
        """Test getting test matrix summary."""
        # Create test entries with different types and statuses
        tests = [
            ("test1", "unit", "passed", "basic"),
            ("test2", "integration", "failed", "standard"),
            ("test3", "ui", "pending", "comprehensive"),
            ("test4", "unit", "passed", "standard"),
        ]
        
        for test_id, test_type, status, coverage in tests:
            sqlite_storage.create_test_entry(
                test_id=test_id,
                test_name=f"Test {test_id}",
                test_type=test_type,
                module_path="src/module",
                coverage_level=coverage
            )
            # Update status
            if status != "pending":
                sqlite_storage.update_test_execution(
                    test_id=test_id,
                    execution_id=f"exec_{test_id}",
                    status=status
                )
        
        summary = sqlite_storage.get_test_matrix_summary()
        
        assert summary['total_tests'] == 4
        assert summary['by_type'] == {"unit": 2, "integration": 1, "ui": 1}
        assert summary['by_status'] == {"passed": 2, "failed": 1, "pending": 1}
        assert summary['by_coverage'] == {"basic": 1, "standard": 2, "comprehensive": 1}


class TestChromaStorage:
    """Test suite for ChromaDB storage."""
    
    @pytest.fixture
    def temp_chroma_dir(self):
        """Create temporary ChromaDB directory."""
        with tempfile.TemporaryDirectory() as tmpdir:
            yield tmpdir
    
    @pytest.fixture
    def chroma_storage(self, temp_chroma_dir):
        """Create ChromaDB storage instance."""
        # Mock chromadb to avoid actual dependency
        with patch('src.metadevdroid.memory.chroma_storage.chromadb'):
            storage = ChromaStorage(persist_directory=temp_chroma_dir)
            # Mock the collection
            storage.collection = Mock()
            storage.client = Mock()
            return storage
    
    def test_initialization(self, chroma_storage, temp_chroma_dir):
        """Test ChromaDB storage initialization."""
        assert chroma_storage.persist_directory == temp_chroma_dir
        assert chroma_storage.collection_name == "qa_embeddings"
    
    def test_add_failure_signature(self, chroma_storage):
        """Test adding failure signatures."""
        failure_id = "failure_123"
        signature_text = "ModuleNotFoundError: No module named 'test_module'"
        metadata = {
            "test_type": "unit",
            "module_path": "src/test_module",
            "error_type": "import_error",
            "timestamp": datetime.utcnow().isoformat()
        }
        
        success = chroma_storage.add_failure_signature(failure_id, signature_text, metadata)
        
        assert success is True
        chroma_storage.collection.add.assert_called_once()
    
    def test_search_similar_failures(self, chroma_storage):
        """Test searching for similar failures."""
        # Mock collection query response
        mock_results = {
            'documents': [["Similar failure signature"]],
            'metadatas': [[{"test_type": "unit", "module_path": "src/test"}]],
            'distances': [[0.15]],
            'ids': [["failure_123"]]
        }
        chroma_storage.collection.query.return_value = mock_results
        
        results = chroma_storage.search_similar_failures("test failure", n_results=5)
        
        assert len(results) == 1
        assert results[0]['document'] == "Similar failure signature"
        assert results[0]['metadata'] == {"test_type": "unit", "module_path": "src/test"}
        assert results[0]['distance'] == 0.15
        assert results[0]['id'] == "failure_123"
    
    def test_add_test_embedding(self, chroma_storage):
        """Test adding test code embeddings."""
        test_id = "test_123"
        test_code = "def test_example():\n    assert True"
        metadata = {"complexity": "low", "priority": "high"}
        
        success = chroma_storage.add_test_embedding(test_id, test_code, "src/module", "unit", metadata)
        
        assert success is True
        chroma_storage.collection.add.assert_called_once()
    
    def test_find_similar_tests(self, chroma_storage):
        """Test finding similar tests."""
        # Mock collection query response
        mock_results = {
            'documents': [["Similar test code"]],
            'metadatas': [[{"test_type": "unit", "module_path": "src/test"}]],
            'distances': [[0.25]],
            'ids': [["test_123"]]
        }
        chroma_storage.collection.query.return_value = mock_results
        
        results = chroma_storage.find_similar_tests("test code query")
        
        assert len(results) == 1
        assert results[0]['document'] == "Similar test code"
    
    def test_get_collection_stats(self, chroma_storage):
        """Test getting collection statistics."""
        # Mock collection responses
        chroma_storage.collection.count.return_value = 10
        chroma_storage.collection.get.return_value = {
            'ids': ['test1', 'test2', 'test3'],
            'documents': ['doc1', 'doc2', 'doc3'],
            'metadatas': ['meta1', 'meta2', 'meta3']
        }
        
        stats = chroma_storage.get_collection_stats()
        
        assert stats['total_documents'] == 10
        assert stats['test_embeddings'] == 3
        assert stats['collection_name'] == "qa_embeddings"


class TestRedisStorage:
    """Test suite for Redis storage."""
    
    @pytest.fixture
    def mock_redis_client(self):
        """Create mock Redis client."""
        mock_client = AsyncMock()
        mock_client.ping = AsyncMock()
        mock_client.setex = AsyncMock(return_value=True)
        mock_client.zadd = AsyncMock(return_value=True)
        mock_client.lpush = AsyncMock(return_value=True)
        mock_client.get = AsyncMock(return_value=None)
        mock_client.zcard = AsyncMock(return_value=0)
        mock_client.zrem = AsyncMock(return_value=1)
        mock_client.delete = AsyncMock(return_value=1)
        mock_client.keys = AsyncMock(return_value=[])
        mock_client.lrange = AsyncMock(return_value=[])
        mock_client.ltrim = AsyncMock(return_value=True)
        mock_client.publish = AsyncMock(return_value=1)
        return mock_client
    
    @pytest.fixture
    def redis_storage(self, mock_redis_client):
        """Create Redis storage with mocked client."""
        with patch('src.metadevdroid.memory.redis_storage.redis.Redis', return_value=mock_redis_client):
            storage = RedisStorage("redis://localhost:6379/0")
            storage.client = mock_redis_client
            return storage
    
    @pytest.mark.asyncio
    async def test_initialization(self, redis_storage, mock_redis_client):
        """Test Redis storage initialization."""
        assert redis_storage.redis_url == "redis://localhost:6379/0"
        mock_redis_client.ping.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_add_alert(self, redis_storage):
        """Test adding alerts."""
        alert_id = "alert_123"
        success = await redis_storage.add_alert(
            alert_id=alert_id,
            alert_type="test_failure",
            title="Test Failed",
            message="Test execution failed",
            priority=AlertPriority.HIGH,
            metadata={"test_id": "test_123"},
            ttl_seconds=3600
        )
        
        assert success is True
        redis_storage.client.setex.assert_called_once()
        redis_storage.client.zadd.assert_called_once()
        redis_storage.client.lpush.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_get_active_alerts(self, redis_storage):
        """Test getting active alerts."""
        # Mock alert data
        alert_data = {
            "alert_id": "alert_123",
            "alert_type": "test_failure",
            "title": "Test Failed",
            "status": "active",
            "priority": "high"
        }
        redis_storage.client.lrange.return_value = ["alert_123"]
        redis_storage.client.get.return_value = json.dumps(alert_data)
        
        alerts = await redis_storage.get_active_alerts(limit=10)
        
        assert len(alerts) == 1
        assert alerts[0]["alert_id"] == "alert_123"
        assert alerts[0]["status"] == "active"
    
    @pytest.mark.asyncio
    async def test_acknowledge_alert(self, redis_storage):
        """Test acknowledging alerts."""
        alert_data = {
            "alert_id": "alert_123",
            "status": "active",
            "timestamp": datetime.utcnow().isoformat()
        }
        redis_storage.client.get.return_value = json.dumps(alert_data)
        
        success = await redis_storage.acknowledge_alert("alert_123", "user_123")
        
        assert success is True
        # Should call setex to update status
        assert redis_storage.client.setex.called
        # Should remove from priority queues
        assert redis_storage.client.zrem.called
    
    @pytest.mark.asyncio
    async def test_get_alert_stats(self, redis_storage):
        """Test getting alert statistics."""
        # Mock priority counts
        redis_storage.client.zcard.side_effect = [5, 3, 2, 1]  # high, medium, low, critical
        redis_storage.client.zrangebyscore.return_value = ["alert1", "alert2"]
        
        stats = await redis_storage.get_alert_stats()
        
        assert stats['high_alerts'] == 5
        assert stats['medium_alerts'] == 3
        assert stats['low_alerts'] == 2
        assert stats['critical_alerts'] == 1
        assert stats['total_active'] == 11
        assert stats['recent_24h'] == 2  # 2 alerts in recent range
    
    @pytest.mark.asyncio
    async def test_add_test_execution_notification(self, redis_storage):
        """Test adding test execution notifications."""
        success = await redis_storage.add_test_execution_notification(
            test_id="test_123",
            execution_id="exec_456",
            status="passed",
            duration_ms=1200,
            metadata={"coverage": 85.5}
        )
        
        assert success is True
        redis_storage.client.lpush.assert_called_once()
        redis_storage.client.ltrim.assert_called_once()
        redis_storage.client.publish.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_cleanup_expired_alerts(self, redis_storage):
        """Test cleaning up expired alerts."""
        # Mock expired alert
        old_time = (datetime.utcnow().replace(day=1) - datetime.timedelta(days=10)).isoformat()
        alert_data = {
            "alert_id": "old_alert",
            "status": "active",
            "timestamp": old_time
        }
        redis_storage.client.keys.return_value = ["alert:old_alert"]
        redis_storage.client.get.return_value = json.dumps(alert_data)
        redis_storage.client.zrem.return_value = 1
        redis_storage.client.delete.return_value = 1
        
        cleaned_count = await redis_storage.cleanup_expired_alerts()
        
        assert cleaned_count == 1
        redis_storage.client.zrem.assert_called()
        redis_storage.client.delete.assert_called()


class TestSharedMemory:
    """Test suite for SharedMemory integration."""
    
    @pytest.fixture
    def mock_shared_memory(self):
        """Create mock shared memory with all storage systems."""
        with patch('src.metadevdroid.memory.shared_memory.SQLiteStorage'):
            with patch('src.metadevdroid.memory.shared_memory.ChromaStorage'):
                with patch('src.metadevdroid.memory.shared_memory.RedisStorage'):
                    memory = SharedMemory(
                        sqlite_path="test.db",
                        chroma_persist_dir="./test_chroma",
                        redis_url="redis://localhost:6379/0"
                    )
                    return memory
    
    @pytest.mark.asyncio
    async def test_shared_memory_initialization(self, mock_shared_memory):
        """Test SharedMemory initialization."""
        assert mock_shared_memory.sqlite is not None
        assert mock_shared_memory.chroma is not None
        assert mock_shared_memory.redis is not None
    
    @pytest.mark.asyncio
    async def test_store_qa_test_plan(self, mock_shared_memory):
        """Test storing QA test plan across all systems."""
        success = await mock_shared_memory.store_qa_test_plan(
            test_id="test_123",
            test_name="QA Test Plan",
            test_type="unit",
            module_path="src/module",
            coverage_level="standard",
            engineer_artifacts={"code": "sample"},
            test_plan={"test_cases": ["case1"]},
            metadata={"priority": "high"}
        )
        
        assert success is True
        # Verify all storage systems were used
        mock_shared_memory.sqlite.create_test_entry.assert_called_once()
        mock_shared_memory.chroma.add_test_embedding.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_update_test_execution_with_failures(self, mock_shared_memory):
        """Test updating test execution and storing failures."""
        success = await mock_shared_memory.update_test_execution_with_failures(
            test_id="test_123",
            execution_id="exec_456",
            status="failed",
            duration_ms=1500,
            error_message="Test assertion failed",
            stack_trace="Traceback...",
            failure_details={
                "signature": "assertion_error",
                "error_type": "test_failure",
                "expected": True,
                "actual": False
            }
        )
        
        assert success is True
        # Verify all systems were updated
        mock_shared_memory.sqlite.update_test_execution.assert_called_once()
        mock_shared_memory.chroma.add_failure_signature.assert_called_once()
        mock_shared_memory.redis.add_alert.assert_called_once()
        mock_shared_memory.redis.add_test_execution_notification.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_find_similar_test_failures(self, mock_shared_memory):
        """Test finding similar test failures across systems."""
        # Mock ChromaDB results
        mock_failures = [
            {
                'id': 'failure_123',
                'document': 'Similar failure occurred',
                'metadata': {'test_type': 'unit', 'module_path': 'src/test'},
                'distance': 0.2
            }
        ]
        mock_shared_memory.chroma.search_similar_failures.return_value = mock_failures
        
        # Mock execution history
        mock_history = [
            {"status": "failed", "execution_id": "exec_1"},
            {"status": "passed", "execution_id": "exec_2"}
        ]
        mock_shared_memory.redis.get_test_execution_history.return_value = mock_history
        mock_shared_memory.sqlite.get_test_by_id.return_value = {"test_name": "Test Example"}
        
        failures = await mock_shared_memory.find_similar_test_failures(
            "test failure query",
            module_path="src/test",
            test_type="unit",
            limit=5
        )
        
        assert len(failures) == 1
        assert failures[0]['id'] == 'failure_123'
        assert 'execution_history' in failures[0]
        assert 'test_entry' in failures[0]
    
    @pytest.mark.asyncio
    async def test_generate_test_matrix_report(self, mock_shared_memory):
        """Test generating comprehensive test matrix report."""
        # Mock all storage system responses
        mock_shared_memory.sqlite.get_test_matrix_summary.return_value = {
            "total_tests": 10,
            "by_type": {"unit": 5, "integration": 3, "ui": 2},
            "recent_failures": []
        }
        mock_shared_memory.chroma.get_collection_stats.return_value = {
            "total_documents": 25,
            "test_embeddings": 15,
            "failure_signatures": 10
        }
        mock_shared_memory.redis.get_alert_stats.return_value = {
            "total_active": 3,
            "high_alerts": 2,
            "medium_alerts": 1
        }
        
        report = await mock_shared_memory.generate_test_matrix_report()
        
        assert 'timestamp' in report
        assert 'test_matrix' in report
        assert 'embeddings' in report
        assert 'alerts' in report
        assert 'storage_systems' in report
        assert report['test_matrix']['total_tests'] == 10
    
    @pytest.mark.asyncio
    async def test_get_recent_alerts(self, mock_shared_memory):
        """Test getting recent alerts."""
        # Mock Redis alerts
        mock_alerts = [
            {
                "alert_id": "alert_1",
                "priority": "high",
                "metadata": {"test_id": "test_123"}
            },
            {
                "alert_id": "alert_2", 
                "priority": "medium",
                "metadata": {"test_id": "test_456"}
            }
        ]
        mock_shared_memory.redis.get_active_alerts.return_value = mock_alerts
        mock_shared_memory.sqlite.get_test_by_id.side_effect = lambda test_id: {"test_name": f"Test {test_id}"}
        
        alerts = await mock_shared_memory.get_recent_alerts(limit=10)
        
        assert len(alerts) == 2
        assert 'test_entry' in alerts[0]
        assert alerts[0]['test_entry']['test_name'] == "Test test_123"
    
    @pytest.mark.asyncio
    async def test_cleanup_expired_data(self, mock_shared_memory):
        """Test cleaning up expired data."""
        mock_shared_memory.redis.cleanup_expired_alerts.return_value = 5
        
        cleanup_stats = await mock_shared_memory.cleanup_expired_data()
        
        assert 'redis_alerts_cleaned' in cleanup_stats
        assert cleanup_stats['redis_alerts_cleaned'] == 5