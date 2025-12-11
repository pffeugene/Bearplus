import pytest
import sys
from unittest.mock import Mock, MagicMock, patch
from metadevdroid.memory.backends.cache import CacheBackend


def test_cache_disabled():
    """Test cache with disabled flag."""
    cache = CacheBackend(enabled=False)
    
    assert cache.is_available() is False
    assert cache.get("key") is None
    assert cache.set("key", "value") is False
    assert cache.delete("key") is False


def test_cache_initialization_failure():
    """Test graceful fallback when Redis initialization fails."""
    mock_redis = MagicMock()
    mock_redis.from_url.side_effect = Exception("Connection failed")
    
    with patch.dict('sys.modules', {'redis': mock_redis}):
        cache = CacheBackend(
            redis_url="redis://localhost:6379",
            enabled=True
        )
        
        assert cache.is_available() is False


def test_cache_get():
    """Test getting values from cache."""
    mock_redis = MagicMock()
    mock_client = Mock()
    mock_redis.from_url.return_value = mock_client
    mock_client.get.return_value = '{"test": "data"}'
    
    with patch.dict('sys.modules', {'redis': mock_redis}):
        cache = CacheBackend(
            redis_url="redis://localhost:6379",
            enabled=True
        )
        
        result = cache.get("test_key")
        
        assert result == {"test": "data"}
        mock_client.get.assert_called_once_with("test_key")


def test_cache_set():
    """Test setting values in cache."""
    mock_redis = MagicMock()
    mock_client = Mock()
    mock_redis.from_url.return_value = mock_client
    
    with patch.dict('sys.modules', {'redis': mock_redis}):
        cache = CacheBackend(
            redis_url="redis://localhost:6379",
            enabled=True,
            default_ttl=3600
        )
        
        result = cache.set("test_key", {"test": "data"}, ttl=1800)
        
        assert result is True
        mock_client.setex.assert_called_once_with("test_key", 1800, '{"test": "data"}')


def test_cache_delete():
    """Test deleting values from cache."""
    mock_redis = MagicMock()
    mock_client = Mock()
    mock_redis.from_url.return_value = mock_client
    
    with patch.dict('sys.modules', {'redis': mock_redis}):
        cache = CacheBackend(
            redis_url="redis://localhost:6379",
            enabled=True
        )
        
        result = cache.delete("test_key")
        
        assert result is True
        mock_client.delete.assert_called_once_with("test_key")


def test_cache_invalidate_pattern():
    """Test invalidating cache by pattern."""
    mock_redis = MagicMock()
    mock_client = Mock()
    mock_redis.from_url.return_value = mock_client
    mock_client.keys.return_value = ["key1", "key2", "key3"]
    
    with patch.dict('sys.modules', {'redis': mock_redis}):
        cache = CacheBackend(
            redis_url="redis://localhost:6379",
            enabled=True
        )
        
        result = cache.invalidate_pattern("test:*")
        
        assert result is True
        mock_client.keys.assert_called_once_with("test:*")
        mock_client.delete.assert_called_once_with("key1", "key2", "key3")


def test_cache_error_handling():
    """Test error handling in cache operations."""
    mock_redis = MagicMock()
    mock_client = Mock()
    mock_redis.from_url.return_value = mock_client
    mock_client.get.side_effect = Exception("Get failed")
    mock_client.setex.side_effect = Exception("Set failed")
    
    with patch.dict('sys.modules', {'redis': mock_redis}):
        cache = CacheBackend(
            redis_url="redis://localhost:6379",
            enabled=True
        )
        
        assert cache.get("key") is None
        assert cache.set("key", "value") is False


def test_cache_is_available_ping_failure():
    """Test availability check when ping fails."""
    mock_redis = MagicMock()
    mock_client = Mock()
    mock_redis.from_url.return_value = mock_client
    mock_client.ping.side_effect = Exception("Ping failed")
    
    with patch.dict('sys.modules', {'redis': mock_redis}):
        cache = CacheBackend(
            redis_url="redis://localhost:6379",
            enabled=True
        )
        
        assert cache.is_available() is False
