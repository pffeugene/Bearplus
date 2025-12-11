from typing import Optional, Any
import json
import logging

logger = logging.getLogger(__name__)


class CacheBackend:
    """Redis cache backend with graceful fallback."""
    
    def __init__(
        self,
        redis_url: Optional[str] = None,
        enabled: bool = False,
        default_ttl: int = 3600
    ):
        self.redis_url = redis_url
        self.enabled = enabled
        self.default_ttl = default_ttl
        self.client = None
        
        if self.enabled and redis_url:
            try:
                import redis
                self.client = redis.from_url(redis_url, decode_responses=True)
                self.client.ping()
                logger.info("Redis cache initialized")
            except Exception as e:
                logger.warning(f"Redis initialization failed: {e}. Continuing without cache.")
                self.enabled = False
    
    def get(self, key: str) -> Optional[Any]:
        """Get a value from cache."""
        if not self.enabled or not self.client:
            return None
        
        try:
            value = self.client.get(key)
            if value:
                return json.loads(value)
            return None
        except Exception as e:
            logger.error(f"Failed to get from cache: {e}")
            return None
    
    def set(self, key: str, value: Any, ttl: Optional[int] = None) -> bool:
        """Set a value in cache."""
        if not self.enabled or not self.client:
            return False
        
        try:
            serialized = json.dumps(value)
            ttl = ttl or self.default_ttl
            self.client.setex(key, ttl, serialized)
            return True
        except Exception as e:
            logger.error(f"Failed to set cache: {e}")
            return False
    
    def delete(self, key: str) -> bool:
        """Delete a value from cache."""
        if not self.enabled or not self.client:
            return False
        
        try:
            self.client.delete(key)
            return True
        except Exception as e:
            logger.error(f"Failed to delete from cache: {e}")
            return False
    
    def invalidate_pattern(self, pattern: str) -> bool:
        """Invalidate all keys matching a pattern."""
        if not self.enabled or not self.client:
            return False
        
        try:
            keys = self.client.keys(pattern)
            if keys:
                self.client.delete(*keys)
            return True
        except Exception as e:
            logger.error(f"Failed to invalidate pattern: {e}")
            return False
    
    def is_available(self) -> bool:
        """Check if cache is available."""
        if not self.enabled or not self.client:
            return False
        
        try:
            self.client.ping()
            return True
        except:
            return False
