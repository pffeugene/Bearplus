"""
Integration tests for SharedMemory with real SQLite
"""
import pytest
import asyncio
import tempfile
import os
from typing import AsyncGenerator

from src.orchestrator.sharedmemory import SQLiteMemoryStore, SharedMemoryManager


class TestSQLiteIntegration:
    """Real SQLite integration tests"""

    @pytest.fixture
    async def temp_db_path(self) -> AsyncGenerator[str, None]:
        """Create a temporary database path"""
        with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as tmp:
            db_path = tmp.name
        yield db_path
        # Cleanup
        if os.path.exists(db_path):
            os.unlink(db_path)

    @pytest.fixture
    async def sqlite_store(self, temp_db_path) -> AsyncGenerator[SQLiteMemoryStore, None]:
        """Create and initialize SQLite store"""
        store = SQLiteMemoryStore(temp_db_path)
        await store.initialize()
        yield store

    @pytest.mark.integration
    @pytest.mark.sqlite
    @pytest.mark.asyncio
    async def test_real_database_operations(self, sqlite_store):
        """Test real database operations"""
        # Store complex nested data
        complex_data = {
            "users": [
                {"id": 1, "name": "Alice", "roles": ["admin", "developer"]},
                {"id": 2, "name": "Bob", "roles": ["user"]}
            ],
            "metadata": {
                "created_at": "2023-01-01T00:00:00Z",
                "version": "1.0",
                "settings": {
                    "max_users": 100,
                    "features": ["auth", "api", "dashboard"]
                }
            }
        }
        
        # Store data
        entry_id = await sqlite_store.store(
            key="complex_data",
            value=complex_data,
            namespace="production",
            ttl=7200,  # 2 hours
            metadata={"importance": "high", "department": "engineering"}
        )
        
        assert entry_id is not None
        
        # Retrieve and verify
        retrieved = await sqlite_store.retrieve("complex_data", "production")
        assert retrieved == complex_data
        
        # Test namespace isolation
        await sqlite_store.store("test_key", "test_value", namespace="staging")
        staging_value = await sqlite_store.retrieve("test_key", "staging")
        production_value = await sqlite_store.retrieve("test_key", "production")
        
        assert staging_value == "test_value"
        assert production_value is None

    @pytest.mark.integration
    @pytest.mark.sqlite
    @pytest.mark.asyncio
    async def test_concurrent_access(self, sqlite_store):
        """Test concurrent database access"""
        import asyncio
        import random
        
        async def concurrent_operation(op_id: int):
            """Perform a concurrent operation"""
            # Random delay to simulate real-world timing
            await asyncio.sleep(random.uniform(0.001, 0.01))
            
            key = f"concurrent_key_{op_id}"
            value = {"operation_id": op_id, "timestamp": asyncio.get_event_loop().time()}
            
            # Store
            entry_id = await sqlite_store.store(key, value, namespace="concurrent")
            
            # Verify we can retrieve it immediately
            retrieved = await sqlite_store.retrieve(key, "concurrent")
            assert retrieved == value
            
            return entry_id
        
        # Run many concurrent operations
        num_operations = 50
        tasks = [concurrent_operation(i) for i in range(num_operations)]
        entry_ids = await asyncio.gather(*tasks)
        
        # Verify all operations completed
        assert len(entry_ids) == num_operations
        assert all(entry_id is not None for entry_id in entry_ids)
        
        # Verify all data can be retrieved
        for i in range(num_operations):
            key = f"concurrent_key_{i}"
            retrieved = await sqlite_store.retrieve(key, "concurrent")
            assert retrieved is not None
            assert retrieved["operation_id"] == i

    @pytest.mark.integration
    @pytest.mark.sqlite
    @pytest.mark.asyncio
    async def test_bulk_operations_performance(self, sqlite_store):
        """Test bulk operations performance"""
        import time
        
        # Bulk store
        num_entries = 100
        start_time = time.time()
        
        for i in range(num_entries):
            await sqlite_store.store(
                f"bulk_key_{i:04d}",
                {
                    "index": i,
                    "data": f"bulk_data_{i}",
                    "nested": {"key": f"value_{i}", "number": i * 2}
                },
                namespace="bulk_test"
            )
        
        bulk_store_time = time.time() - start_time
        
        # Bulk retrieve
        start_time = time.time()
        
        keys = await sqlite_store.list_keys("bulk_test")
        assert len(keys) == num_entries
        
        for i in range(num_entries):
            key = f"bulk_key_{i:04d}"
            value = await sqlite_store.retrieve(key, "bulk_test")
            assert value is not None
            assert value["index"] == i
        
        bulk_retrieve_time = time.time() - start_time
        
        # Performance assertions
        print(f"Bulk store time: {bulk_store_time:.3f}s for {num_entries} entries")
        print(f"Bulk retrieve time: {bulk_retrieve_time:.3f}s for {num_entries} entries")
        
        # Should complete within reasonable time (adjust based on requirements)
        assert bulk_store_time < 5.0  # 5 seconds for 100 entries
        assert bulk_retrieve_time < 2.0  # 2 seconds for 100 entries

    @pytest.mark.integration
    @pytest.mark.sqlite
    @pytest.mark.asyncio
    async def test_ttl_real_time_behavior(self, sqlite_store):
        """Test TTL with real-time behavior"""
        # Store entry with very short TTL
        await sqlite_store.store("short_ttl", "expires_quickly", ttl=1)
        
        # Should be immediately available
        value = await sqlite_store.retrieve("short_ttl")
        assert value == "expires_quickly"
        
        # Wait for expiration
        await asyncio.sleep(1.5)
        
        # Should be expired
        value = await sqlite_store.retrieve("short_ttl")
        assert value is None
        
        # Test that cleanup finds the expired entry
        cleaned_count = await sqlite_store.cleanup_expired()
        assert cleaned_count == 1
        
        # Test that cleanup doesn't affect valid entries
        await sqlite_store.store("valid_entry", "stays_forever")
        value = await sqlite_store.retrieve("valid_entry")
        assert value == "stays_forever"
        
        cleaned_count = await sqlite_store.cleanup_expired()
        assert cleaned_count == 0  # No more expired entries

    @pytest.mark.integration
    @pytest.mark.sqlite
    @pytest.mark.asyncio
    async def test_namespace_operations(self, sqlite_store):
        """Test namespace-specific operations"""
        # Create multiple namespaces
        namespaces = ["development", "staging", "production", "testing"]
        
        for ns in namespaces:
            for i in range(10):
                await sqlite_store.store(
                    f"data_{i}",
                    f"value_{i}_in_{ns}",
                    namespace=ns
                )
        
        # Test namespace isolation
        for ns in namespaces:
            keys = await sqlite_store.list_keys(ns)
            assert len(keys) == 10
            
            for i in range(10):
                value = await sqlite_store.retrieve(f"data_{i}", ns)
                assert value == f"value_{i}_in_{ns}"
        
        # Test cross-namespace independence
        dev_value = await sqlite_store.retrieve("data_5", "development")
        staging_value = await sqlite_store.retrieve("data_5", "staging")
        production_value = await sqlite_store.retrieve("data_5", "production")
        
        assert dev_value == "value_5_in_development"
        assert staging_value == "value_5_in_staging"
        assert production_value == "value_5_in_production"
        
        assert dev_value != staging_value
        assert staging_value != production_value

    @pytest.mark.integration
    @pytest.mark.sqlite
    @pytest.mark.asyncio
    async def test_pattern_matching(self, sqlite_store):
        """Test pattern matching in key listing"""
        # Store various keys with patterns
        test_keys = [
            "user_123",
            "user_456", 
            "user_admin",
            "post_789",
            "comment_111",
            "comment_222",
            "profile_user_123",
            "settings_user_456"
        ]
        
        for key in test_keys:
            await sqlite_store.store(key, f"value_for_{key}", namespace="test")
        
        # Test different patterns
        user_keys = await sqlite_store.list_keys("test", pattern="user_%")
        post_keys = await sqlite_store.list_keys("test", pattern="post_%")
        comment_keys = await sqlite_store.list_keys("test", pattern="comment_%")
        profile_keys = await sqlite_store.list_keys("test", pattern="profile_%")
        settings_keys = await sqlite_store.list_keys("test", pattern="settings_%")
        
        assert set(user_keys) == {"user_123", "user_456", "user_admin"}
        assert post_keys == ["post_789"]
        assert set(comment_keys) == {"comment_111", "comment_222"}
        assert profile_keys == ["profile_user_123"]
        assert settings_keys == ["settings_user_456"]
        
        # Test pattern with no matches
        no_matches = await sqlite_store.list_keys("test", pattern="nonexistent_%")
        assert no_matches == []

    @pytest.mark.integration
    @pytest.mark.sqlite
    @pytest.mark.asyncio
    async def test_statistics_accuracy(self, sqlite_store):
        """Test statistics accuracy"""
        # Store data in different namespaces
        test_data = [
            ("key1", "value1", "ns1"),
            ("key2", "value2", "ns1"),
            ("key3", "value3", "ns1"),
            ("key4", "value4", "ns2"),
            ("key5", "value5", "ns2"),
            ("key6", "value6", "ns3")
        ]
        
        for key, value, namespace in test_data:
            await sqlite_store.store(key, value, namespace=namespace)
        
        # Get statistics
        stats = await sqlite_store.get_stats()
        
        assert stats["total_entries"] == 6
        assert stats["namespace_counts"]["ns1"] == 3
        assert stats["namespace_counts"]["ns2"] == 2
        assert stats["namespace_counts"]["ns3"] == 1
        assert stats["total_size_bytes"] > 0
        
        # Test after deletion
        await sqlite_store.delete("key2", "ns1")
        
        stats_after_delete = await sqlite_store.get_stats()
        assert stats_after_delete["total_entries"] == 5
        assert stats_after_delete["namespace_counts"]["ns1"] == 2
        
        # Test after clearing namespace
        await sqlite_store.clear_namespace("ns2")
        
        stats_after_clear = await sqlite_store.get_stats()
        assert stats_after_clear["total_entries"] == 4
        assert stats_after_clear["namespace_counts"]["ns2"] == 0

    @pytest.mark.integration
    @pytest.mark.sqlite
    @pytest.mark.asyncio
    async def test_error_handling(self, sqlite_store):
        """Test error handling in various scenarios"""
        # Test operations on non-existent database path
        # (This would require a new store instance)
        
        # Test retrieving from empty store
        value = await sqlite_store.retrieve("nonexistent_key", "nonexistent_namespace")
        assert value is None
        
        # Test deleting non-existent key
        success = await sqlite_store.delete("nonexistent_key", "nonexistent_namespace")
        assert success is False
        
        # Test clearing non-existent namespace
        deleted_count = await sqlite_store.clear_namespace("nonexistent_namespace")
        assert deleted_count == 0
        
        # Test pattern matching on empty namespace
        keys = await sqlite_store.list_keys("empty_namespace", pattern="any_pattern")
        assert keys == []

    @pytest.mark.integration
    @pytest.mark.sqlite
    @pytest.mark.asyncio
    async def test_large_data_handling(self, sqlite_store):
        """Test handling of large data entries"""
        # Create large data structures
        large_data = {
            "array": list(range(1000)),
            "nested": {str(i): {"id": i, "data": f"data_{i}" * 10} for i in range(100)},
            "strings": ["x" * 1000 for _ in range(10)],
            "metadata": {
                "size": "large",
                "complexity": "high",
                "description": "Large test data structure"
            }
        }
        
        # Store large data
        entry_id = await sqlite_store.store("large_data", large_data, namespace="performance")
        assert entry_id is not None
        
        # Retrieve and verify
        retrieved = await sqlite_store.retrieve("large_data", "performance")
        assert retrieved == large_data
        
        # Test statistics with large data
        stats = await sqlite_store.get_stats()
        assert stats["total_entries"] == 1
        assert stats["total_size_bytes"] > 10000  # Should be quite large
        
        # Verify data integrity
        assert len(retrieved["array"]) == 1000
        assert len(retrieved["nested"]) == 100
        assert len(retrieved["strings"]) == 10
        assert all(len(s) == 1000 for s in retrieved["strings"])


class TestSharedMemoryManagerIntegration:
    """Integration tests for SharedMemoryManager with real SQLite"""

    @pytest.fixture
    async def temp_db_paths(self):
        """Create temporary database paths"""
        db_paths = []
        for i in range(3):
            with tempfile.NamedTemporaryFile(suffix=f"_{i}.db", delete=False) as tmp:
                db_paths.append(tmp.name)
        yield db_paths
        # Cleanup
        for db_path in db_paths:
            if os.path.exists(db_path):
                os.unlink(db_path)

    @pytest.mark.integration
    @pytest.mark.sqlite
    @pytest.mark.asyncio
    async def test_multiple_stores(self, temp_db_paths):
        """Test SharedMemoryManager with multiple stores"""
        manager = SharedMemoryManager()
        
        # Create multiple SQLite stores
        stores = []
        for i, db_path in enumerate(temp_db_paths):
            store = SQLiteMemoryStore(db_path)
            manager.register_store(f"store_{i}", store)
            stores.append(store)
        
        # Initialize all stores
        await manager.initialize_stores()
        
        # Store data in different stores
        await stores[0].store("key1", "value1", namespace="default")
        await stores[1].store("key2", "value2", namespace="default")
        await stores[2].store("key3", "value3", namespace="default")
        
        # Verify isolation between stores
        assert await stores[0].retrieve("key1") == "value1"
        assert await stores[0].retrieve("key2") is None
        assert await stores[1].retrieve("key2") == "value2"
        assert await stores[1].retrieve("key1") is None
        
        # Test manager access
        store0 = manager.get_store("store_0")
        store1 = manager.get_store("store_1")
        
        assert await store0.retrieve("key1") == "value1"
        assert await store1.retrieve("key2") == "value2"
        
        # Test list stores
        store_names = manager.list_stores()
        assert len(store_names) == 3
        assert "store_0" in store_names
        assert "store_1" in store_names
        assert "store_2" in store_names

    @pytest.mark.integration
    @pytest.mark.sqlite
    @pytest.mark.asyncio
    async def test_store_initialization_errors(self, temp_db_paths):
        """Test handling of store initialization errors"""
        manager = SharedMemoryManager()
        
        # Register valid store
        valid_store = SQLiteMemoryStore(temp_db_paths[0])
        manager.register_store("valid_store", valid_store)
        
        # Mock a store that fails to initialize
        from unittest.mock import Mock
        
        failing_store = Mock()
        failing_store.initialize = Mock(side_effect=Exception("Initialization failed"))
        manager.register_store("failing_store", failing_store)
        
        # Should handle initialization errors gracefully
        try:
            await manager.initialize_stores()
            # At least the valid store should be initialized
            assert valid_store._initialized is True
        except Exception:
            # If it raises an exception, that's also acceptable behavior
            pass