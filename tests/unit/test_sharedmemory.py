"""
Unit tests for SharedMemory implementations
"""
import pytest
import asyncio
from unittest.mock import Mock, AsyncMock, patch
import json
import os
import tempfile

from src.orchestrator.sharedmemory import (
    SharedMemoryInterface, SQLiteMemoryStore, PostgreSQLMemoryStore,
    SharedMemoryManager, MemoryEntry
)


class TestMemoryEntry:
    """Test MemoryEntry dataclass"""

    def test_memory_entry_creation(self):
        """Test creating a MemoryEntry"""
        from datetime import datetime
        
        entry = MemoryEntry(
            id="entry_123",
            key="test_key",
            value={"data": "test_value"},
            namespace="test_namespace",
            created_at=datetime.now(),
            updated_at=datetime.now(),
            ttl=3600,
            metadata={"created_by": "test"}
        )
        
        assert entry.id == "entry_123"
        assert entry.key == "test_key"
        assert entry.value == {"data": "test_value"}
        assert entry.namespace == "test_namespace"
        assert entry.ttl == 3600
        assert entry.metadata == {"created_by": "test"}


class TestSQLiteMemoryStore:
    """Test SQLiteMemoryStore class"""

    @pytest.fixture
    async def temp_db_path(self):
        """Create a temporary database path"""
        with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as tmp:
            db_path = tmp.name
        yield db_path
        # Cleanup
        if os.path.exists(db_path):
            os.unlink(db_path)

    @pytest.fixture
    async def sqlite_store(self, temp_db_path):
        """Create a SQLiteMemoryStore for testing"""
        store = SQLiteMemoryStore(temp_db_path)
        await store.initialize()
        yield store

    @pytest.mark.asyncio
    async def test_initialize(self, sqlite_store):
        """Test database initialization"""
        assert sqlite_store._initialized is True
        assert os.path.exists(sqlite_store.db_path)

    @pytest.mark.asyncio
    async def test_store_and_retrieve(self, sqlite_store):
        """Test storing and retrieving data"""
        # Store data
        entry_id = await sqlite_store.store(
            key="test_key",
            value={"message": "Hello, World!"},
            namespace="test_ns",
            ttl=3600,
            metadata={"test": True}
        )
        
        assert entry_id is not None
        assert len(entry_id) > 0
        
        # Retrieve data
        retrieved_value = await sqlite_store.retrieve("test_key", "test_ns")
        assert retrieved_value == {"message": "Hello, World!"}

    @pytest.mark.asyncio
    async def test_store_and_retrieve_different_namespaces(self, sqlite_store):
        """Test storing data in different namespaces"""
        # Store in namespace1
        await sqlite_store.store("key1", "value1", namespace="ns1")
        
        # Store in namespace2
        await sqlite_store.store("key1", "value2", namespace="ns2")
        
        # Retrieve from respective namespaces
        value1 = await sqlite_store.retrieve("key1", "ns1")
        value2 = await sqlite_store.retrieve("key1", "ns2")
        
        assert value1 == "value1"
        assert value2 == "value2"

    @pytest.mark.asyncio
    async def test_retrieve_nonexistent_key(self, sqlite_store):
        """Test retrieving nonexistent key"""
        value = await sqlite_store.retrieve("nonexistent", "default")
        assert value is None

    @pytest.mark.asyncio
    async def test_retrieve_wrong_namespace(self, sqlite_store):
        """Test retrieving key from wrong namespace"""
        await sqlite_store.store("key1", "value1", namespace="ns1")
        
        value = await sqlite_store.retrieve("key1", "ns2")
        assert value is None

    @pytest.mark.asyncio
    async def test_delete_existing_key(self, sqlite_store):
        """Test deleting existing key"""
        # Store data
        await sqlite_store.store("delete_me", "test_value", namespace="test")
        
        # Verify it exists
        value = await sqlite_store.retrieve("delete_me", "test")
        assert value == "test_value"
        
        # Delete it
        success = await sqlite_store.delete("delete_me", "test")
        assert success is True
        
        # Verify it's gone
        value = await sqlite_store.retrieve("delete_me", "test")
        assert value is None

    @pytest.mark.asyncio
    async def test_delete_nonexistent_key(self, sqlite_store):
        """Test deleting nonexistent key"""
        success = await sqlite_store.delete("nonexistent", "default")
        assert success is False

    @pytest.mark.asyncio
    async def test_list_keys_all(self, sqlite_store):
        """Test listing all keys"""
        # Store some data
        await sqlite_store.store("key1", "value1", namespace="ns1")
        await sqlite_store.store("key2", "value2", namespace="ns1")
        await sqlite_store.store("key3", "value3", namespace="ns2")
        
        # List keys
        keys_ns1 = await sqlite_store.list_keys("ns1")
        keys_ns2 = await sqlite_store.list_keys("ns2")
        
        assert "key1" in keys_ns1
        assert "key2" in keys_ns1
        assert "key3" not in keys_ns1
        
        assert "key3" in keys_ns2
        assert "key1" not in keys_ns2

    @pytest.mark.asyncio
    async def test_list_keys_with_pattern(self, sqlite_store):
        """Test listing keys with pattern matching"""
        # Store some data
        await sqlite_store.store("user_1", "value1", namespace="default")
        await sqlite_store.store("user_2", "value2", namespace="default")
        await sqlite_store.store("post_1", "value3", namespace="default")
        await sqlite_store.store("comment_1", "value4", namespace="default")
        
        # List keys with pattern
        user_keys = await sqlite_store.list_keys("default", pattern="user_%")
        post_keys = await sqlite_store.list_keys("default", pattern="post_%")
        
        assert set(user_keys) == {"user_1", "user_2"}
        assert post_keys == ["post_1"]

    @pytest.mark.asyncio
    async def test_clear_namespace(self, sqlite_store):
        """Test clearing a namespace"""
        # Store data in multiple namespaces
        await sqlite_store.store("key1", "value1", namespace="ns1")
        await sqlite_store.store("key2", "value2", namespace="ns1")
        await sqlite_store.store("key3", "value3", namespace="ns2")
        
        # Clear namespace ns1
        deleted_count = await sqlite_store.clear_namespace("ns1")
        assert deleted_count == 2
        
        # Verify ns1 is empty but ns2 remains
        keys_ns1 = await sqlite_store.list_keys("ns1")
        keys_ns2 = await sqlite_store.list_keys("ns2")
        
        assert len(keys_ns1) == 0
        assert keys_ns2 == ["key3"]

    @pytest.mark.asyncio
    async def test_get_stats(self, sqlite_store):
        """Test getting store statistics"""
        # Store some data
        await sqlite_store.store("key1", "value1", namespace="ns1")
        await sqlite_store.store("key2", "value2", namespace="ns1")
        await sqlite_store.store("key3", "value3", namespace="ns2")
        
        stats = await sqlite_store.get_stats()
        
        assert stats["total_entries"] == 3
        assert stats["namespace_counts"]["ns1"] == 2
        assert stats["namespace_counts"]["ns2"] == 1
        assert stats["total_size_bytes"] > 0
        assert stats["database_path"] == sqlite_store.db_path

    @pytest.mark.asyncio
    async def test_cleanup_expired(self, sqlite_store):
        """Test cleanup of expired entries"""
        from datetime import datetime, timedelta
        
        # Store an entry with 1 second TTL
        await sqlite_store.store("temporary", "temp_value", ttl=1)
        
        # Verify it exists
        value = await sqlite_store.retrieve("temporary")
        assert value == "temp_value"
        
        # Wait for expiration
        await asyncio.sleep(1.1)
        
        # Cleanup expired entries
        cleaned_count = await sqlite_store.cleanup_expired()
        assert cleaned_count == 1
        
        # Verify it's gone
        value = await sqlite_store.retrieve("temporary")
        assert value is None


class TestPostgreSQLMemoryStore:
    """Test PostgreSQLMemoryStore class"""

    @pytest.fixture
    def mock_postgres_store(self):
        """Create a mock PostgreSQL store"""
        # For now, just test the structure without actual DB connection
        # In real tests, you'd need a test PostgreSQL database
        connection_string = "postgresql://test:test@localhost/test_db"
        store = PostgreSQLMemoryStore(connection_string)
        return store

    def test_postgres_store_creation(self, mock_postgres_store):
        """Test PostgreSQL store creation"""
        assert mock_postgres_store.connection_string == "postgresql://test:test@localhost/test_db"
        assert mock_postgres_store._initialized is False

    @pytest.mark.asyncio
    async def test_initialize_without_connection(self, mock_postgres_store):
        """Test initialization without actual database connection"""
        # This should fail since we don't have a real PostgreSQL connection
        with pytest.raises(Exception):  # Likely ImportError for asyncpg
            await mock_postgres_store.initialize()


class TestSharedMemoryManager:
    """Test SharedMemoryManager class"""

    @pytest.fixture
    def memory_manager(self):
        """Create a SharedMemoryManager for testing"""
        return SharedMemoryManager()

    def test_manager_creation(self, memory_manager):
        """Test SharedMemoryManager creation"""
        assert memory_manager._stores == {}

    def test_register_store(self, memory_manager):
        """Test registering a store"""
        mock_store = Mock(spec=SharedMemoryInterface)
        memory_manager.register_store("test_store", mock_store)
        
        assert "test_store" in memory_manager._stores
        assert memory_manager._stores["test_store"] == mock_store

    def test_get_existing_store(self, memory_manager):
        """Test getting an existing store"""
        mock_store = Mock(spec=SharedMemoryInterface)
        memory_manager.register_store("existing_store", mock_store)
        
        retrieved = memory_manager.get_store("existing_store")
        assert retrieved == mock_store

    def test_get_nonexistent_store(self, memory_manager):
        """Test getting a nonexistent store"""
        retrieved = memory_manager.get_store("nonexistent")
        assert retrieved is None

    def test_get_default_store(self, memory_manager):
        """Test getting the default store"""
        mock_store = Mock(spec=SharedMemoryInterface)
        memory_manager.register_store("default", mock_store)
        
        retrieved = memory_manager.get_store()
        assert retrieved == mock_store

    def test_list_stores(self, memory_manager):
        """Test listing registered stores"""
        store1 = Mock(spec=SharedMemoryInterface)
        store2 = Mock(spec=SharedMemoryInterface)
        
        memory_manager.register_store("store1", store1)
        memory_manager.register_store("store2", store2)
        
        stores = memory_manager.list_stores()
        assert "store1" in stores
        assert "store2" in stores
        assert len(stores) == 2

    @pytest.mark.asyncio
    async def test_initialize_stores(self, memory_manager):
        """Test initializing all registered stores"""
        store1 = Mock(spec=SharedMemoryInterface)
        store1.initialize = AsyncMock()
        
        store2 = Mock(spec=SharedMemoryInterface)
        store2.initialize = AsyncMock()
        
        memory_manager.register_store("store1", store1)
        memory_manager.register_store("store2", store2)
        
        await memory_manager.initialize_stores()
        
        store1.initialize.assert_called_once()
        store2.initialize.assert_called_once()

    @pytest.mark.asyncio
    async def test_initialize_stores_without_init_method(self, memory_manager):
        """Test initializing stores without initialize method"""
        store1 = Mock(spec=SharedMemoryInterface)
        # Don't set initialize method
        
        memory_manager.register_store("store1", store1)
        
        # Should not raise an error
        await memory_manager.initialize_stores()


# Integration tests for SQLite with real async operations
@pytest.mark.integration
@pytest.mark.sqlite
class TestSQLiteIntegration:
    """Integration tests for SQLite memory store"""

    @pytest.fixture
    async def integration_store(self):
        """Create a SQLite store for integration testing"""
        with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as tmp:
            db_path = tmp.name
        
        store = SQLiteMemoryStore(db_path)
        await store.initialize()
        yield store
        
        # Cleanup
        if os.path.exists(db_path):
            os.unlink(db_path)

    @pytest.mark.asyncio
    async def test_concurrent_operations(self, integration_store):
        """Test concurrent store operations"""
        import asyncio
        
        async def store_and_retrieve(key_suffix, value, namespace="default"):
            entry_id = await integration_store.store(
                f"concurrent_key_{key_suffix}",
                value,
                namespace=namespace
            )
            retrieved = await integration_store.retrieve(f"concurrent_key_{key_suffix}", namespace)
            return entry_id, retrieved
        
        # Run concurrent operations
        tasks = [
            store_and_retrieve(i, f"value_{i}")
            for i in range(10)
        ]
        
        results = await asyncio.gather(*tasks)
        
        # Verify all operations succeeded
        for i, (entry_id, retrieved_value) in enumerate(results):
            assert entry_id is not None
            assert retrieved_value == f"value_{i}"

    @pytest.mark.asyncio
    async def test_bulk_operations(self, integration_store):
        """Test bulk store and retrieval operations"""
        # Store multiple entries
        for i in range(50):
            await integration_store.store(
                f"bulk_key_{i}",
                {"index": i, "data": f"bulk_data_{i}"},
                namespace="bulk_ns"
            )
        
        # List all keys
        keys = await integration_store.list_keys("bulk_ns")
        assert len(keys) == 50
        
        # Retrieve specific entries
        for i in range(0, 50, 10):
            value = await integration_store.retrieve(f"bulk_key_{i}", "bulk_ns")
            assert value["index"] == i
            assert value["data"] == f"bulk_data_{i}"

    @pytest.mark.asyncio
    async def test_ttl_functionality(self, integration_store):
        """Test TTL functionality with real time"""
        # Store entry with short TTL
        await integration_store.store("ttl_key", "ttl_value", ttl=1)
        
        # Verify it exists immediately
        value = await integration_store.retrieve("ttl_key")
        assert value == "ttl_value"
        
        # Wait for expiration
        await asyncio.sleep(1.5)
        
        # Should be expired
        value = await integration_store.retrieve("ttl_key")
        assert value is None
        
        # Cleanup should find and remove expired entry
        cleaned = await integration_store.cleanup_expired()
        assert cleaned == 1

    @pytest.mark.asyncio
    async def test_metadata_storage(self, integration_store):
        """Test storing and retrieving metadata"""
        metadata = {
            "created_by": "test_user",
            "created_at": "2023-01-01T00:00:00Z",
            "tags": ["important", "test"],
            "version": 1
        }
        
        await integration_store.store(
            "metadata_key",
            "test_value",
            metadata=metadata
        )
        
        # Store doesn't have a direct method to retrieve metadata,
        # but we can verify it through stats or database inspection
        stats = await integration_store.get_stats()
        assert stats["total_entries"] == 1