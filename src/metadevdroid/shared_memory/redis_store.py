"""Redis store for quick lookups and caching."""

import json
from typing import Any, Dict, List, Optional

try:
    import redis
    REDIS_AVAILABLE = True
except ImportError:
    REDIS_AVAILABLE = False


class RedisStore:
    """Redis-based store for quick lookups and caching."""
    
    def __init__(
        self,
        host: str = "localhost",
        port: int = 6379,
        db: int = 0,
        password: Optional[str] = None,
    ):
        """Initialize Redis store.
        
        Args:
            host: Redis host
            port: Redis port
            db: Redis database number
            password: Redis password (if required)
        """
        self.host = host
        self.port = port
        self.db = db
        self.password = password
        
        if not REDIS_AVAILABLE:
            self.client = None
            self._mock_data: Dict[str, str] = {}
            return
        
        try:
            self.client = redis.Redis(
                host=host,
                port=port,
                db=db,
                password=password,
                decode_responses=True,
            )
            # Test connection
            self.client.ping()
        except Exception as e:
            print(f"Error connecting to Redis: {e}. Using mock mode.")
            self.client = None
            self._mock_data: Dict[str, str] = {}
    
    def set_key(
        self,
        key: str,
        value: Any,
        ttl: Optional[int] = None,
    ) -> bool:
        """Set a key-value pair.
        
        Args:
            key: Key name
            value: Value to store (will be JSON-serialized)
            ttl: Time-to-live in seconds (optional)
            
        Returns:
            True if successful, False otherwise
        """
        try:
            serialized_value = json.dumps(value)
            
            if self.client is None:
                # Mock mode
                self._mock_data[key] = serialized_value
                return True
            
            if ttl:
                self.client.setex(key, ttl, serialized_value)
            else:
                self.client.set(key, serialized_value)
            
            return True
        except Exception as e:
            print(f"Error setting key: {e}")
            return False
    
    def get_key(self, key: str) -> Optional[Any]:
        """Get a value by key.
        
        Args:
            key: Key name
            
        Returns:
            Deserialized value or None if not found
        """
        try:
            if self.client is None:
                # Mock mode
                value = self._mock_data.get(key)
            else:
                value = self.client.get(key)
            
            if value:
                return json.loads(value)
            
            return None
        except Exception as e:
            print(f"Error getting key: {e}")
            return None
    
    def delete_key(self, key: str) -> bool:
        """Delete a key.
        
        Args:
            key: Key name
            
        Returns:
            True if successful, False otherwise
        """
        try:
            if self.client is None:
                # Mock mode
                if key in self._mock_data:
                    del self._mock_data[key]
                return True
            
            self.client.delete(key)
            return True
        except Exception as e:
            print(f"Error deleting key: {e}")
            return False
    
    def exists(self, key: str) -> bool:
        """Check if a key exists.
        
        Args:
            key: Key name
            
        Returns:
            True if key exists, False otherwise
        """
        try:
            if self.client is None:
                # Mock mode
                return key in self._mock_data
            
            return bool(self.client.exists(key))
        except Exception as e:
            print(f"Error checking key existence: {e}")
            return False
    
    def set_hash(self, name: str, mapping: Dict[str, Any]) -> bool:
        """Set multiple fields in a hash.
        
        Args:
            name: Hash name
            mapping: Dictionary of field-value pairs
            
        Returns:
            True if successful, False otherwise
        """
        try:
            serialized_mapping = {k: json.dumps(v) for k, v in mapping.items()}
            
            if self.client is None:
                # Mock mode
                self._mock_data[f"hash:{name}"] = json.dumps(serialized_mapping)
                return True
            
            self.client.hset(name, mapping=serialized_mapping)
            return True
        except Exception as e:
            print(f"Error setting hash: {e}")
            return False
    
    def get_hash(self, name: str) -> Dict[str, Any]:
        """Get all fields from a hash.
        
        Args:
            name: Hash name
            
        Returns:
            Dictionary of field-value pairs
        """
        try:
            if self.client is None:
                # Mock mode
                data = self._mock_data.get(f"hash:{name}")
                if data:
                    serialized_mapping = json.loads(data)
                    return {k: json.loads(v) for k, v in serialized_mapping.items()}
                return {}
            
            data = self.client.hgetall(name)
            return {k: json.loads(v) for k, v in data.items()}
        except Exception as e:
            print(f"Error getting hash: {e}")
            return {}
    
    def cache_analysis(
        self,
        analysis_id: str,
        analysis_data: Dict[str, Any],
        ttl: int = 3600,
    ) -> bool:
        """Cache an analysis result for quick lookup.
        
        Args:
            analysis_id: Analysis identifier
            analysis_data: Analysis data to cache
            ttl: Time-to-live in seconds (default: 1 hour)
            
        Returns:
            True if successful, False otherwise
        """
        return self.set_key(f"analysis:{analysis_id}", analysis_data, ttl=ttl)
    
    def get_cached_analysis(self, analysis_id: str) -> Optional[Dict[str, Any]]:
        """Retrieve a cached analysis.
        
        Args:
            analysis_id: Analysis identifier
            
        Returns:
            Cached analysis data or None if not found
        """
        return self.get_key(f"analysis:{analysis_id}")
