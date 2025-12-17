"""
Metrics service for Prometheus-friendly monitoring and analytics.
"""

import streamlit as st
import time
import logging
from typing import Dict, Any, List, Optional
from datetime import datetime, timedelta
from collections import defaultdict, deque
import threading
import json

from streamlit_ui.utils.constants import METRICS_PREFIX, DEFAULT_METRICS_PORT

logger = logging.getLogger(__name__)

class MetricsService:
    """Service for collecting and exposing metrics data."""
    
    def __init__(self):
        """Initialize metrics service."""
        self.metrics = defaultdict(lambda: defaultdict(int))
        self.timers = defaultdict(list)
        self.gauges = defaultdict(float)
        self.histograms = defaultdict(list)
        self.start_time = time.time()
        
        # Thread-safe data structures
        self._metrics_lock = threading.Lock()
        self._timers_lock = threading.Lock()
        
        # Performance tracking
        self.api_call_times = deque(maxlen=1000)
        self.error_counts = defaultdict(int)
        self.success_counts = defaultdict(int)
        
        # User activity tracking
        self.user_sessions = {}
        self.page_views = defaultdict(int)
        self.user_actions = defaultdict(int)
        
        # Real-time metrics
        self.active_connections = 0
        self.websocket_events = 0
        self.websocket_errors = 0
        
        # Initialize default metrics
        self._initialize_default_metrics()
    
    def _initialize_default_metrics(self) -> None:
        """Initialize default metric counters."""
        default_counters = [
            'app_start',
            'app_sessions_total',
            'api_requests_total',
            'api_errors_total',
            'projects_created',
            'projects_completed',
            'jobs_started',
            'jobs_completed',
            'jobs_failed',
            'batch_operations',
            'websocket_connections_total',
            'websocket_messages_sent',
            'websocket_messages_received',
            'page_views_total',
            'user_actions_total'
        ]
        
        with self._metrics_lock:
            for counter in default_counters:
                if counter not in self.metrics['counter']:
                    self.metrics['counter'][counter] = 0
    
    # Counter metrics
    def increment_counter(self, metric_name: str, value: int = 1, labels: Dict[str, str] = None) -> None:
        """
        Increment a counter metric.
        
        Args:
            metric_name: Name of the metric
            value: Value to increment by (default: 1)
            labels: Optional labels for the metric
        """
        with self._metrics_lock:
            if labels:
                metric_key = f"{metric_name}{''.join(f'_{k}_{v}' for k, v in sorted(labels.items()))}"
            else:
                metric_key = metric_name
            
            self.metrics['counter'][metric_key] += value
    
    # Timer metrics
    def record_timer(self, metric_name: str, duration: float, labels: Dict[str, str] = None) -> None:
        """
        Record a timer metric.
        
        Args:
            metric_name: Name of the metric
            duration: Duration in seconds
            labels: Optional labels for the metric
        """
        with self._timers_lock:
            if labels:
                metric_key = f"{metric_name}{''.join(f'_{k}_{v}' for k, v in sorted(labels.items()))}"
            else:
                metric_key = metric_name
            
            self.histograms[metric_key].append(duration)
            
            # Keep only last 1000 values for performance
            if len(self.histograms[metric_key]) > 1000:
                self.histograms[metric_key] = self.histograms[metric_key][-1000:]
    
    def time_function(self, metric_name: str, labels: Dict[str, str] = None):
        """
        Context manager for timing function execution.
        
        Args:
            metric_name: Name of the metric
            labels: Optional labels for the metric
        """
        return TimerContext(self, metric_name, labels)
    
    # Gauge metrics
    def set_gauge(self, metric_name: str, value: float, labels: Dict[str, str] = None) -> None:
        """
        Set a gauge metric.
        
        Args:
            metric_name: Name of the metric
            value: Value to set
            labels: Optional labels for the metric
        """
        with self._metrics_lock:
            if labels:
                metric_key = f"{metric_name}{''.join(f'_{k}_{v}' for k, v in sorted(labels.items()))}"
            else:
                metric_key = metric_name
            
            self.gauges[metric_key] = value
    
    # Application-specific metrics
    def record_app_start(self) -> None:
        """Record application start."""
        self.increment_counter('app_start')
        self.increment_counter('app_sessions_total')
        self.set_gauge('app_active_sessions', self.get_active_session_count())
    
    def record_api_request(self, endpoint: str, method: str, duration: float, success: bool) -> None:
        """
        Record API request metrics.
        
        Args:
            endpoint: API endpoint
            method: HTTP method
            duration: Request duration in seconds
            success: Whether request was successful
        """
        # Record timing
        self.record_timer(f'{METRICS_PREFIX}_api_request_duration', duration)
        self.api_call_times.append(duration)
        
        # Increment counters
        labels = {'endpoint': endpoint, 'method': method}
        self.increment_counter('api_requests_total', labels=labels)
        
        if success:
            self.increment_counter('api_success_total', labels=labels)
            self.success_counts[f"{method}_{endpoint}"] += 1
        else:
            self.increment_counter('api_errors_total', labels=labels)
            self.increment_counter('api_failures_total', labels=labels)
            self.error_counts[f"{method}_{endpoint}"] += 1
    
    def record_project_created(self) -> None:
        """Record project creation."""
        self.increment_counter('projects_created')
        self.increment_counter('user_actions_total', labels={'action': 'project_create'})
    
    def record_project_completed(self) -> None:
        """Record project completion."""
        self.increment_counter('projects_completed')
    
    def record_job_started(self) -> None:
        """Record job start."""
        self.increment_counter('jobs_started')
        self.increment_counter('user_actions_total', labels={'action': 'job_start'})
    
    def record_job_completed(self) -> None:
        """Record job completion."""
        self.increment_counter('jobs_completed')
    
    def record_job_failed(self) -> None:
        """Record job failure."""
        self.increment_counter('jobs_failed')
    
    def record_job_action(self, action: str) -> None:
        """
        Record job-related action.
        
        Args:
            action: Action type (start, pause, cancel, resume)
        """
        self.increment_counter('user_actions_total', labels={'action': f'job_{action}'})
    
    def record_batch_operation(self) -> None:
        """Record batch operation."""
        self.increment_counter('batch_operations')
        self.increment_counter('user_actions_total', labels={'action': 'batch_launch'})
    
    def record_page_view(self, page_name: str) -> None:
        """
        Record page view.
        
        Args:
            page_name: Name of the page viewed
        """
        self.increment_counter('page_views_total', labels={'page': page_name})
        self.page_views[page_name] += 1
    
    def record_user_action(self, action: str, resource: str = None) -> None:
        """
        Record user action.
        
        Args:
            action: Action type
            resource: Resource involved
        """
        labels = {'action': action}
        if resource:
            labels['resource'] = resource
        
        self.increment_counter('user_actions_total', labels=labels)
    
    def record_job_update(self) -> None:
        """Record job status update."""
        self.increment_counter('job_updates_total')
    
    def record_websocket_connection(self, event_type: str = 'connect') -> None:
        """
        Record WebSocket connection event.
        
        Args:
            event_type: Type of event (connect, disconnect, error)
        """
        if event_type == 'connect':
            self.active_connections += 1
            self.increment_counter('websocket_connections_total')
        elif event_type == 'disconnect':
            self.active_connections = max(0, self.active_connections - 1)
        elif event_type == 'error':
            self.websocket_errors += 1
            self.increment_counter('websocket_errors_total')
        
        # Update gauge
        self.set_gauge('websocket_active_connections', self.active_connections)
    
    def record_websocket_message(self, direction: str = 'sent') -> None:
        """
        Record WebSocket message.
        
        Args:
            direction: Message direction (sent, received)
        """
        self.websocket_events += 1
        
        if direction == 'sent':
            self.increment_counter('websocket_messages_sent')
        else:
            self.increment_counter('websocket_messages_received')
    
    def record_error(self, error_type: str, context: str = None) -> None:
        """
        Record error occurrence.
        
        Args:
            error_type: Type of error
            context: Additional context
        """
        labels = {'error_type': error_type}
        if context:
            labels['context'] = context
        
        self.increment_counter('errors_total', labels=labels)
    
    # Metrics retrieval
    def get_counter(self, metric_name: str) -> int:
        """
        Get counter value.
        
        Args:
            metric_name: Name of the counter
            
        Returns:
            Counter value
        """
        with self._metrics_lock:
            return self.metrics['counter'].get(metric_name, 0)
    
    def get_timer_data(self, metric_name: str) -> Dict[str, float]:
        """
        Get timer statistics.
        
        Args:
            metric_name: Name of the timer
            
        Returns:
            Dictionary with timer statistics
        """
        with self._timers_lock:
            values = self.histograms.get(metric_name, [])
            
            if not values:
                return {}
            
            values.sort()
            n = len(values)
            
            return {
                'count': n,
                'avg': sum(values) / n,
                'min': values[0],
                'max': values[-1],
                'p50': values[int(n * 0.5)],
                'p90': values[int(n * 0.9)],
                'p95': values[int(n * 0.95)],
                'p99': values[int(n * 0.99)]
            }
    
    def get_gauge(self, metric_name: str) -> float:
        """
        Get gauge value.
        
        Args:
            metric_name: Name of the gauge
            
        Returns:
            Gauge value
        """
        with self._metrics_lock:
            return self.gauges.get(metric_name, 0.0)
    
    def get_all_metrics(self) -> Dict[str, Any]:
        """
        Get all collected metrics.
        
        Returns:
            Dictionary containing all metrics
        """
        with self._metrics_lock, self._timers_lock:
            uptime = time.time() - self.start_time
            
            return {
                'counters': dict(self.metrics['counter']),
                'gauges': dict(self.gauges),
                'timers': {
                    name: self.get_timer_data(name)
                    for name in self.histograms.keys()
                },
                'performance': {
                    'api_avg_response_time': self.get_average_api_response_time(),
                    'api_success_rate': self.get_api_success_rate(),
                    'error_rate': self.get_error_rate(),
                    'uptime_seconds': uptime,
                    'uptime_hours': uptime / 3600
                },
                'activity': {
                    'active_connections': self.active_connections,
                    'websocket_events': self.websocket_events,
                    'websocket_errors': self.websocket_errors,
                    'page_views': dict(self.page_views),
                    'user_actions': dict(self.user_actions)
                },
                'errors': {
                    'api_errors': dict(self.error_counts),
                    'success_counts': dict(self.success_counts)
                }
            }
    
    def get_prometheus_metrics(self) -> str:
        """
        Get metrics in Prometheus format.
        
        Returns:
            Metrics in Prometheus text format
        """
        metrics = []
        
        with self._metrics_lock, self._timers_lock:
            # Add counters
            for name, value in self.metrics['counter'].items():
                metrics.append(f"{METRICS_PREFIX}_{name} {value}")
            
            # Add gauges
            for name, value in self.gauges.items():
                metrics.append(f"{METRICS_PREFIX}_{name} {value}")
            
            # Add timer histograms
            for name, values in self.histograms.items():
                if values:
                    avg = sum(values) / len(values)
                    metrics.append(f"{METRICS_PREFIX}_{name}_avg {avg}")
                    metrics.append(f"{METRICS_PREFIX}_{name}_count {len(values)}")
                    metrics.append(f"{METRICS_PREFIX}_{name}_max {max(values)}")
                    metrics.append(f"{METRICS_PREFIX}_{name}_min {min(values)}")
            
            # Add application uptime
            uptime = time.time() - self.start_time
            metrics.append(f"{METRICS_PREFIX}_uptime_seconds {uptime}")
        
        return '\n'.join(metrics)
    
    def get_average_api_response_time(self) -> float:
        """
        Get average API response time.
        
        Returns:
            Average response time in seconds
        """
        if not self.api_call_times:
            return 0.0
        
        return sum(self.api_call_times) / len(self.api_call_times)
    
    def get_api_success_rate(self) -> float:
        """
        Get API success rate as percentage.
        
        Returns:
            Success rate percentage
        """
        total_requests = sum(self.success_counts.values()) + sum(self.error_counts.values())
        if total_requests == 0:
            return 100.0
        
        successful_requests = sum(self.success_counts.values())
        return (successful_requests / total_requests) * 100
    
    def get_error_rate(self) -> float:
        """
        Get error rate as percentage.
        
        Returns:
            Error rate percentage
        """
        total_requests = sum(self.success_counts.values()) + sum(self.error_counts.values())
        if total_requests == 0:
            return 0.0
        
        error_requests = sum(self.error_counts.values())
        return (error_requests / total_requests) * 100
    
    def get_active_session_count(self) -> int:
        """
        Get number of active user sessions.
        
        Returns:
            Active session count
        """
        # This would typically track actual sessions
        # For now, we'll use a simple approach
        return self.get_counter('app_sessions_total')
    
    def export_metrics_json(self) -> str:
        """
        Export metrics as JSON string.
        
        Returns:
            JSON string containing metrics
        """
        return json.dumps(self.get_all_metrics(), indent=2, default=str)
    
    def reset_metrics(self) -> None:
        """Reset all metrics (useful for testing)."""
        with self._metrics_lock, self._timers_lock:
            self.metrics.clear()
            self.timers.clear()
            self.gauges.clear()
            self.histograms.clear()
            self.api_call_times.clear()
            self.error_counts.clear()
            self.success_counts.clear()
            self.page_views.clear()
            self.user_actions.clear()
            
            # Reset connection counts
            self.active_connections = 0
            self.websocket_events = 0
            self.websocket_errors = 0
            self.start_time = time.time()
            
            # Re-initialize default metrics
            self._initialize_default_metrics()

class TimerContext:
    """Context manager for timing function execution."""
    
    def __init__(self, metrics_service: MetricsService, metric_name: str, labels: Dict[str, str] = None):
        """
        Initialize timer context.
        
        Args:
            metrics_service: Metrics service instance
            metric_name: Name of the metric
            labels: Optional labels for the metric
        """
        self.metrics_service = metrics_service
        self.metric_name = metric_name
        self.labels = labels
        self.start_time = None
    
    def __enter__(self):
        """Start timing."""
        self.start_time = time.time()
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        """Stop timing and record duration."""
        if self.start_time:
            duration = time.time() - self.start_time
            self.metrics_service.record_timer(self.metric_name, duration, self.labels)

# Utility functions for common metrics
def get_session_metrics() -> Dict[str, Any]:
    """
    Get session-specific metrics.
    
    Returns:
        Dictionary containing session metrics
    """
    session_id = st.session_state.get('session_id', 'unknown')
    user_info = st.session_state.get('user_info', {})
    
    return {
        'session_id': session_id,
        'user': user_info.get('username', 'anonymous'),
        'login_time': user_info.get('login_time'),
        'projects_created': st.session_state.performance_stats.get('projects_created', 0),
        'api_calls': st.session_state.performance_stats.get('api_calls_today', 0),
        'errors': st.session_state.performance_stats.get('errors_encountered', 0)
    }

def record_user_session_start() -> None:
    """Record the start of a user session."""
    if hasattr(st.session_state, 'metrics_service'):
        st.session_state.metrics_service.record_app_start()

def record_user_activity(action: str, resource: str = None) -> None:
    """
    Record user activity.
    
    Args:
        action: Action performed by user
        resource: Resource involved in the action
    """
    if hasattr(st.session_state, 'metrics_service'):
        st.session_state.metrics_service.record_user_action(action, resource)