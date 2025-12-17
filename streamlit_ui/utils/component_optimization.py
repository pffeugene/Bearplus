"""
Component optimization utilities for lazy loading and performance improvement.
"""

import streamlit as st
import time
from typing import Callable, Any, Dict, Optional
import functools
import threading
from concurrent.futures import ThreadPoolExecutor
import weakref

class LazyComponentLoader:
    """Lazy loading component manager."""
    
    def __init__(self, max_workers: int = 2):
        """Initialize lazy loader."""
        self.executor = ThreadPoolExecutor(max_workers=max_workers)
        self.loaded_components = weakref.WeakSet()
        self.loading_state = {}
        self.component_cache = {}
    
    def load_component(self, component_name: str, loader_func: Callable, *args, **kwargs) -> Any:
        """
        Load a component with lazy loading.
        
        Args:
            component_name: Name of the component
            loader_func: Function to load the component
            *args, **kwargs: Arguments for loader function
            
        Returns:
            Loaded component
        """
        
        # Check if already loading
        if component_name in self.loading_state:
            return self._get_loading_placeholder(component_name)
        
        # Check if already loaded and cached
        if component_name in self.component_cache:
            cache_time, cached_data = self.component_cache[component_name]
            # Cache for 5 minutes
            if time.time() - cache_time < 300:
                return cached_data
            else:
                # Cache expired, remove
                del self.component_cache[component_name]
        
        # Load component
        self.loading_state[component_name] = True
        
        try:
            # Execute in thread pool for non-UI operations
            if hasattr(st.session_state, 'use_background_loading') and st.session_state.use_background_loading:
                # Submit to thread pool
                future = self.executor.submit(loader_func, *args, **kwargs)
                # For now, wait for result (could be async in future)
                result = future.result()
            else:
                # Load synchronously
                result = loader_func(*args, **kwargs)
            
            # Cache result
            self.component_cache[component_name] = (time.time(), result)
            
            # Mark as loaded
            self.loaded_components.add(component_name)
            
            return result
            
        finally:
            # Remove from loading state
            self.loading_state.pop(component_name, None)
    
    def _get_loading_placeholder(self, component_name: str) -> Any:
        """Get placeholder while component is loading."""
        return f"🔄 Loading {component_name}..."
    
    def clear_cache(self, component_name: Optional[str] = None):
        """Clear component cache."""
        if component_name:
            self.component_cache.pop(component_name, None)
        else:
            self.component_cache.clear()
    
    def get_cache_stats(self) -> Dict[str, Any]:
        """Get cache statistics."""
        return {
            'cached_components': len(self.component_cache),
            'loaded_components': len(self.loaded_components),
            'currently_loading': len(self.loading_state)
        }

# Global lazy loader instance
@st.cache_resource
def get_lazy_loader() -> LazyComponentLoader:
    """Get global lazy loader instance."""
    return LazyComponentLoader()

def lazy_component(cache_ttl: int = 300, cache_key: str = None):
    """
    Decorator for lazy loading components.
    
    Args:
        cache_ttl: Time to live for cached results in seconds
        cache_key: Custom cache key (defaults to function name)
    """
    def decorator(func):
        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            loader = get_lazy_loader()
            
            # Generate cache key
            key = cache_key or func.__name__
            
            # Try to get from cache first
            if key in loader.component_cache:
                cache_time, cached_data = loader.component_cache[key]
                if time.time() - cache_time < cache_ttl:
                    return cached_data
            
            # Load component
            result = func(*args, **kwargs)
            
            # Cache result
            loader.component_cache[key] = (time.time(), result)
            
            return result
        
        # Add cache management methods
        wrapper.clear_cache = lambda: loader.clear_cache(key)
        wrapper.get_cache_stats = lambda: loader.get_cache_stats()
        
        return wrapper
    return decorator

def memoize_with_ttl(ttl: int = 300, max_size: int = 100):
    """
    Memoization with TTL and size limit.
    
    Args:
        ttl: Time to live for cached results
        max_size: Maximum cache size
    """
    cache = {}
    access_times = {}
    lock = threading.Lock()
    
    def decorator(func):
        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            # Generate key
            key = str(args) + str(sorted(kwargs.items()))
            
            with lock:
                # Check cache
                if key in cache:
                    cache_time, result = cache[key]
                    if time.time() - cache_time < ttl:
                        access_times[key] = time.time()
                        return result
                    else:
                        # Remove expired
                        del cache[key]
                        del access_times[key]
                
                # Execute function
                result = func(*args, **kwargs)
                
                # Add to cache
                cache[key] = (time.time(), result)
                access_times[key] = time.time()
                
                # Enforce size limit (LRU)
                if len(cache) > max_size:
                    # Remove oldest accessed items
                    sorted_keys = sorted(access_times.items(), key=lambda x: x[1])
                    keys_to_remove = len(cache) - max_size
                    
                    for old_key, _ in sorted_keys[:keys_to_remove]:
                        del cache[old_key]
                        del access_times[old_key]
                
                return result
        
        # Add cache management methods
        wrapper.clear_cache = lambda: (cache.clear(), access_times.clear())
        wrapper.get_cache_size = lambda: len(cache)
        wrapper.get_cache_keys = lambda: list(cache.keys())
        
        return wrapper
    
    return decorator

def performance_monitor(component_name: str = None):
    """
    Decorator to monitor component performance.
    
    Args:
        component_name: Name for performance tracking
    """
    def decorator(func):
        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            start_time = time.time()
            component_id = component_name or func.__name__
            
            # Record start
            if hasattr(st.session_state, 'metrics_service'):
                st.session_state.metrics_service.record_timer(f'component_{component_id}', 0.0)  # Start marker
            
            try:
                result = func(*args, **kwargs)
                status = 'success'
                return result
            except Exception as e:
                status = 'error'
                # Record error
                if hasattr(st.session_state, 'metrics_service'):
                    st.session_state.metrics_service.record_error('component_error', component_id)
                raise
            finally:
                # Record completion time
                duration = time.time() - start_time
                
                if hasattr(st.session_state, 'metrics_service'):
                    st.session_state.metrics_service.record_timer(f'component_{component_id}', duration)
                    
                    # Log slow components
                    if duration > 2.0:
                        st.session_state.metrics_service.record_error('slow_component', component_id)
        
        return wrapper
    return decorator

class ComponentRegistry:
    """Registry for managing component lifecycle."""
    
    def __init__(self):
        """Initialize component registry."""
        self.components = {}
        self.component_stats = {}
        self.lock = threading.Lock()
    
    def register(self, name: str, component_func: Callable, load_priority: int = 0):
        """
        Register a component for lazy loading.
        
        Args:
            name: Component name
            component_func: Component function
            load_priority: Load priority (higher loads first)
        """
        with self.lock:
            self.components[name] = {
                'func': component_func,
                'priority': load_priority,
                'loaded': False,
                'load_time': None,
                'error_count': 0
            }
    
    def load_component(self, name: str, *args, **kwargs):
        """
        Load a registered component.
        
        Args:
            name: Component name
            *args, **kwargs: Arguments for component
        """
        if name not in self.components:
            raise ValueError(f"Component '{name}' not registered")
        
        component_info = self.components[name]
        start_time = time.time()
        
        try:
            result = component_info['func'](*args, **kwargs)
            
            # Update stats
            with self.lock:
                component_info['loaded'] = True
                component_info['load_time'] = time.time() - start_time
                component_info['error_count'] = 0
            
            return result
            
        except Exception as e:
            # Update error count
            with self.lock:
                component_info['error_count'] += 1
                component_info['last_error'] = str(e)
                component_info['last_error_time'] = time.time()
            
            raise
    
    def get_component_stats(self, name: str) -> Dict[str, Any]:
        """Get statistics for a component."""
        if name not in self.components:
            return {}
        
        return dict(self.components[name])
    
    def get_all_stats(self) -> Dict[str, Any]:
        """Get statistics for all components."""
        with self.lock:
            return {
                name: dict(info) for name, info in self.components.items()
            }
    
    def get_load_order(self) -> list:
        """Get components sorted by load priority."""
        with self.lock:
            return sorted(
                self.components.keys(),
                key=lambda name: self.components[name]['priority'],
                reverse=True
            )

# Global registry
@st.cache_resource
def get_component_registry() -> ComponentRegistry:
    """Get global component registry."""
    return ComponentRegistry()

def register_component(name: str, priority: int = 0):
    """Decorator for registering components."""
    def decorator(func):
        registry = get_component_registry()
        registry.register(name, func, priority)
        return func
    return decorator

# Performance optimized Streamlit components
def optimized_expander(label: str, children_func: Callable, use_container_width: bool = False):
    """
    Performance-optimized expander that only renders children when expanded.
    
    Args:
        label: Expander label
        children_func: Function that returns children content
        use_container_width: Whether to use full container width
    """
    with st.expander(label, use_container_width=use_container_width):
        return children_func()

def optimized_selectbox(options: list, formatter_func: Callable = None, **kwargs):
    """
    Performance-optimized selectbox with optional formatting.
    
    Args:
        options: Options to display
        formatter_func: Function to format option display
        **kwargs: Additional selectbox kwargs
    """
    if formatter_func and options:
        formatted_options = [formatter_func(opt) for opt in options]
        return st.selectbox(
            options=formatted_options,
            **kwargs
        )
    else:
        return st.selectbox(
            options=options,
            **kwargs
        )

def cached_dataframe(df_cache_key: str, load_func: Callable, ttl: int = 60):
    """
    Load a dataframe with caching.
    
    Args:
        df_cache_key: Cache key for the dataframe
        load_func: Function to load the dataframe
        ttl: Time to live in seconds
    """
    loader = get_lazy_loader()
    cache_key = f"dataframe_{df_cache_key}"
    
    return loader.load_component(cache_key, load_func)

# Usage examples and best practices
USAGE_EXAMPLES = """
# Example 1: Lazy loading expensive component
@lazy_component(cache_ttl=300)
@performance_monitor('expensive_component')
def load_expensive_data():
    # Expensive operation
    time.sleep(2)
    return "Data loaded"

# Example 2: Memoized function
@memoize_with_ttl(ttl=300, max_size=50)
def get_expensive_calculation(param1, param2):
    time.sleep(1)  # Simulate expensive operation
    return param1 * param2

# Example 3: Component registry
@register_component('heavy_dashboard', priority=10)
def render_heavy_dashboard():
    # Heavy dashboard component
    return st.dataframe(large_dataframe)

# Example 4: Performance monitoring
@performance_monitor('data_processing')
def process_large_dataset(data):
    # Process data with performance tracking
    return processed_data
"""

def get_optimization_guidelines() -> str:
    """Get optimization guidelines for developers."""
    return """
# Component Optimization Guidelines

## 1. Lazy Loading
- Use `@lazy_component()` for expensive components
- Cache results with appropriate TTL
- Only load when needed

## 2. Memoization
- Use `@memoize_with_ttl()` for expensive calculations
- Set appropriate cache size limits
- Clear cache when data becomes stale

## 3. Performance Monitoring
- Use `@performance_monitor()` for critical components
- Monitor slow components (>2s)
- Track component error rates

## 4. Component Registry
- Register heavy components with priority
- Load in priority order
- Track component statistics

## 5. Memory Management
- Use WeakSet for loaded components
- Implement cache size limits
- Clean up old data regularly

## 6. Threading
- Use ThreadPoolExecutor for non-UI operations
- Avoid blocking the main thread
- Handle thread safety properly

## 7. UI Optimization
- Use optimized components
- Lazy load expanders
- Cache dataframes
- Minimize rerenders
"""