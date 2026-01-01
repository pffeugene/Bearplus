"""Session cache implementation using Redis."""

from typing import Any, Optional, Dict
import json
import redis.asyncio as redis
from datetime import timedelta

from metadevdroid.core.logging import get_logger
from metadevdroid.core.config import get_config as get_settings

logger = get_logger(__name__)


class SessionCache:
    """Redis-based session cache for storing temporary data."""

    def __init__(self) -> None:
        """Initialize Redis connection."""
        self.settings = get_settings()
        self.redis_url = self.settings.redis_url
        
        # Parse Redis URL to extract host, port, db
        # Format: redis://host:port/db
        url_parts = self.redis_url.replace("redis://", "").split(":")
        host = url_parts[0]
        port = int(url_parts[1].split("/")[0]) if len(url_parts) > 1 else 6379
        db = int(url_parts[1].split("/")[1]) if len(url_parts) > 1 and "/" in url_parts[1] else self.settings.redis_db
        
        self.redis_client = redis.Redis(
            host=host,
            port=port,
            db=db,
            decode_responses=True
        )
        
        logger.info(f"SessionCache initialized with Redis at {host}:{port}/{db}")

    async def get(self, key: str) -> Optional[Any]:
        """Get a value from the cache.
        
        Args:
            key: Cache key
            
        Returns:
            Cached value or None if not found
        """
        try:
            value = await self.redis_client.get(key)
            if value:
                return json.loads(value)
            return None
        except Exception as e:
            logger.error(f"Error getting cache key {key}: {e}")
            return None

    async def set(
        self,
        key: str,
        value: Any,
        expire: Optional[int] = None
    ) -> bool:
        """Set a value in the cache.
        
        Args:
            key: Cache key
            value: Value to cache
            expire: Expiration time in seconds (optional)
            
        Returns:
            True if successful, False otherwise
        """
        try:
            serialized_value = json.dumps(value)
            if expire:
                await self.redis_client.setex(key, expire, serialized_value)
            else:
                await self.redis_client.set(key, serialized_value)
            return True
        except Exception as e:
            logger.error(f"Error setting cache key {key}: {e}")
            return False

    async def delete(self, key: str) -> bool:
        """Delete a key from the cache.
        
        Args:
            key: Cache key to delete
            
        Returns:
            True if successful, False otherwise
        """
        try:
            result = await self.redis_client.delete(key)
            return result > 0
        except Exception as e:
            logger.error(f"Error deleting cache key {key}: {e}")
            return False

    async def exists(self, key: str) -> bool:
        """Check if a key exists in the cache.
        
        Args:
            key: Cache key to check
            
        Returns:
            True if key exists, False otherwise
        """
        try:
            result = await self.redis_client.exists(key)
            return bool(result)
        except Exception as e:
            logger.error(f"Error checking cache key {key}: {e}")
            return False

    async def clear_pattern(self, pattern: str) -> int:
        """Clear all keys matching a pattern.
        
        Args:
            pattern: Redis pattern to match (e.g., "session:*")
            
        Returns:
            Number of keys deleted
        """
        try:
            keys = await self.redis_client.keys(pattern)
            if keys:
                result = await self.redis_client.delete(*keys)
                return result
            return 0
        except Exception as e:
            logger.error(f"Error clearing pattern {pattern}: {e}")
            return 0

    async def get_session_data(self, session_id: str) -> Dict[str, Any]:
        """Get all session data.
        
        Args:
            session_id: Session identifier
            
        Returns:
            Session data dictionary
        """
        try:
            pattern = f"session:{session_id}:*"
            keys = await self.redis_client.keys(pattern)
            session_data = {}
            
            for key in keys:
                value = await self.redis_client.get(key)
                if value:
                    # Extract the field name from the key
                    field = key.split(":", 2)[-1]  # Get everything after "session:{session_id}:"
                    session_data[field] = json.loads(value)
                    
            return session_data
        except Exception as e:
            logger.error(f"Error getting session data for {session_id}: {e}")
            return {}

    async def set_session_data(
        self,
        session_id: str,
        data: Dict[str, Any],
        expire: int = 3600
    ) -> bool:
        """Set session data with expiration.
        
        Args:
            session_id: Session identifier
            data: Data to store
            expire: Expiration time in seconds
            
        Returns:
            True if successful, False otherwise
        """
        try:
            pipeline = self.redis_client.pipeline()
            
            for key, value in data.items():
                cache_key = f"session:{session_id}:{key}"
                serialized_value = json.dumps(value)
                pipeline.setex(cache_key, expire, serialized_value)
                
            await pipeline.execute()
            return True
        except Exception as e:
            logger.error(f"Error setting session data for {session_id}: {e}")
            return False

    async def close(self) -> None:
        """Close the Redis connection."""
        try:
            await self.redis_client.close()
        except Exception as e:
            logger.error(f"Error closing Redis connection: {e}")