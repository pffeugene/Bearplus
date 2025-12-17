"""
Smart caching service for optimizing API calls and reducing latency.
"""

import streamlit as st
import hashlib
import json
import time
from typing import Any, Dict, Optional, Tuple
from functools import wraps
import threading

class SmartCache:
    """Smart caching service with TTL and memory management."""
    
    def __init__(self, max_size: int = 1000, default_ttl: int = 300):
        """
        Initialize smart cache.
        
        Args:
            max_size: Maximum number of cached items
            default_ttl: Default time-to-live in seconds
        """
        self.max_size = max_size
        self.default_ttl = default_ttl
        self.cache = {}
        self.access_times = {}
        self.lock = threading.RLock()
        self.hit_count = 0
        self.miss_count = 0
        self.cleanup_frequency = 100  # Cleanup every 100 operations
    
    def _generate_key(self, func_name: str, args: tuple, kwargs: dict) -> str:
        """Generate cache key from function call."""
        key_data = {
            'func': func_name,
            'args': args,
            'kwargs': kwargs
        }
        key_string = json.dumps(key_data, sort_keys=True, default=str)
        return hashlib.md5(key_string.encode()).hexdigest()
    
    def _is_expired(self, timestamp: float) -> bool:
        """Check if cache entry is expired."""
        return time.time() - timestamp > self.default_ttl
    
    def _cleanup_expired(self) -> None:
        """Remove expired entries and enforce size limit."""
        with self.lock:
            current_time = time.time()
            expired_keys = []
            
            # Remove expired entries
            for key, (data, timestamp) in list(self.cache.items()):
                if current_time - timestamp > self.default_ttl:
                    expired_keys.append(key)
            
            for key in expired_keys:
                del self.cache[key]
                del self.access_times[key]
            
            # Enforce size limit using LRU
            if len(self.cache) > self.max_size:
                # Sort by access time and remove oldest
                sorted_keys = sorted(self.access_times.items(), key=lambda x: x[1])
                keys_to_remove = len(self.cache) - self.max_size
                
                for key, _ in sorted_keys[:keys_to_remove]:
                    del self.cache[key]
                    del self.access_times[key]
    
    def get(self, key: str) -> Optional[Any]:
        """Get value from cache."""
        with self.lock:
            if key in self.cache:
                data, timestamp = self.cache[key]
                if not self._is_expired(timestamp):
                    self.access_times[key] = time.time()
                    self.hit_count += 1
                    return data
                else:
                    # Remove expired entry
                    del self.cache[key]
                    del self.access_times[key]
            
            self.miss_count += 1
            return None
    
    def set(self, key: str, value: Any, ttl: Optional[int] = None) -> None:
        """Set value in cache."""
        with self.lock:
            if ttl:
                self.default_ttl = ttl
            
            self.cache[key] = (value, time.time())
            self.access_times[key] = time.time()
            
            # Cleanup periodically
            if len(self.cache) % self.cleanup_frequency == 0:
                self._cleanup_expired()
    
    def invalidate(self, pattern: str = None) -> None:
        """Invalidate cache entries."""
        with self.lock:
            if pattern is None:
                # Clear all
                self.cache.clear()
                self.access_times.clear()
            else:
                # Clear matching pattern
                keys_to_remove = [k for k in self.cache.keys() if pattern in k]
                for key in keys_to_remove:
                    del self.cache[key]
                    del self.access_times[key]
    
    def get_stats(self) -> Dict[str, Any]:
        """Get cache statistics."""
        with self.lock:
            total_requests = self.hit_count + self.miss_count
            hit_rate = (self.hit_count / total_requests * 100) if total_requests > 0 else 0
            
            return {
                'size': len(self.cache),
                'max_size': self.max_size,
                'hits': self.hit_count,
                'misses': self.miss_count,
                'hit_rate': f"{hit_rate:.2f}%",
                'memory_usage_mb': self._estimate_memory_usage()
            }
    
    def _estimate_memory_usage(self) -> float:
        """Estimate memory usage in MB."""
        try:
            import sys
            total_size = 0
            for value, _ in self.cache.values():
                total_size += sys.getsizeof(json.dumps(value, default=str))
            return total_size / (1024 * 1024)
        except:
            return 0.0
    
    def clear(self) -> None:
        """Clear all cache entries."""
        with self.lock:
            self.cache.clear()
            self.access_times.clear()
            self.hit_count = 0
            self.miss_count = 0

# Global cache instance
@st.cache_resource
def get_smart_cache() -> SmartCache:
    """Get global cache instance."""
    return SmartCache()

def cache_api_response(ttl: int = 300, cache_key: str = None):
    """Decorator for caching API responses."""
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            cache = get_smart_cache()
            
            # Generate cache key
            if cache_key:
                key = cache_key
            else:
                key = cache._generate_key(func.__name__, args, kwargs)
            
            # Try to get from cache
            cached_result = cache.get(key)
            if cached_result is not None:
                return cached_result
            
            # Call function and cache result
            result = func(*args, **kwargs)
            if result and hasattr(result, 'get') and result.get('success'):
                cache.set(key, result, ttl)
            
            return result
        return wrapper
    return decorator

def cache_data(ttl: int = 300):
    """Decorator for caching general data."""
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            cache = get_smart_cache()
            key = cache._generate_key(func.__name__, args, kwargs)
            
            cached_result = cache.get(key)
            if cached_result is not None:
                return cached_result
            
            result = func(*args, **kwargs)
            cache.set(key, result, ttl)
            return result
        return wrapper
    return decorator

# Specific cache functions for common data
@cache_data(ttl=600)  # 10 minutes
def get_cached_projects() -> list:
    """Get cached projects list."""
    if hasattr(st.session_state, 'rest_client'):
        return st.session_state.rest_client.get_projects()
    return []

@cache_data(ttl=60)  # 1 minute
def get_cached_jobs() -> list:
    """Get cached jobs list."""
    if hasattr(st.session_state, 'rest_client'):
        return st.session_state.rest_client.get_active_jobs()
    return []

@cache_api_response(ttl=300)  # 5 minutes
def get_cached_system_info() -> dict:
    """Get cached system information."""
    if hasattr(st.session_state, 'rest_client'):
        return st.session_state.rest_client.get_server_info()
    return {'success': False, 'message': 'Cache miss'}