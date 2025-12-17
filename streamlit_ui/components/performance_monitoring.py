"""
Performance monitoring component for displaying system health and metrics.
"""

import streamlit as st
import time
import psutil
import plotly.graph_objects as go
import plotly.express as px
from typing import Dict, Any, List
from datetime import datetime, timedelta
import threading

from streamlit_ui.services.cache_service import get_smart_cache

def render_performance_monitoring():
    """Render performance monitoring dashboard."""
    
    st.header("📊 Performance Monitoring")
    
    # System overview
    render_system_overview()
    
    # Real-time metrics
    render_real_time_metrics()
    
    # Cache performance
    render_cache_performance()
    
    # Memory usage
    render_memory_usage()
    
    # API performance
    render_api_performance()
    
    # WebSocket statistics
    render_websocket_stats()
    
    # Performance recommendations
    render_recommendations()

def render_system_overview():
    """Render system overview metrics."""
    
    st.subheader("🖥️ System Overview")
    
    col1, col2, col3, col4 = st.columns(4)
    
    with col1:
        # CPU usage
        cpu_percent = psutil.cpu_percent(interval=1)
        st.metric(
            "CPU Usage",
            f"{cpu_percent:.1f}%",
            delta=None,
            help="Current CPU utilization"
        )
    
    with col2:
        # Memory usage
        memory = psutil.virtual_memory()
        st.metric(
            "Memory Usage",
            f"{memory.percent:.1f}%",
            delta=f"{memory.used / (1024**3):.1f}GB used",
            help="Current memory utilization"
        )
    
    with col3:
        # Disk usage
        disk = psutil.disk_usage('/')
        st.metric(
            "Disk Usage",
            f"{disk.percent:.1f}%",
            delta=f"{disk.used / (1024**3):.1f}GB used",
            help="Current disk utilization"
        )
    
    with col4:
        # Network connections
        try:
            connections = len(psutil.net_connections())
            st.metric(
                "Network Connections",
                connections,
                help="Active network connections"
            )
        except:
            st.metric("Network Connections", "N/A")
    
    # System load over time
    render_system_load_chart()

def render_system_load_chart():
    """Render system load chart over time."""
    
    # Get system load history (last 10 measurements)
    if 'system_load_history' not in st.session_state:
        st.session_state.system_load_history = []
    
    # Current load
    current_load = {
        'timestamp': datetime.now(),
        'cpu': psutil.cpu_percent(),
        'memory': psutil.virtual_memory().percent
    }
    
    st.session_state.system_load_history.append(current_load)
    
    # Keep only last 10 measurements
    if len(st.session_state.system_load_history) > 10:
        st.session_state.system_load_history = st.session_state.system_load_history[-10:]
    
    # Create chart
    if len(st.session_state.system_load_history) >= 2:
        df_data = []
        for item in st.session_state.system_load_history:
            df_data.append({
                'Time': item['timestamp'].strftime('%H:%M:%S'),
                'CPU %': item['cpu'],
                'Memory %': item['memory']
            })
        
        fig = go.Figure()
        fig.add_trace(go.Scatter(
            x=[d['Time'] for d in df_data],
            y=[d['CPU %'] for d in df_data],
            mode='lines+markers',
            name='CPU %',
            line=dict(color='blue', width=2)
        ))
        
        fig.add_trace(go.Scatter(
            x=[d['Time'] for d in df_data],
            y=[d['Memory %'] for d in df_data],
            mode='lines+markers',
            name='Memory %',
            line=dict(color='orange', width=2)
        ))
        
        fig.update_layout(
            title="System Load History (Last 10 measurements)",
            xaxis_title="Time",
            yaxis_title="Usage %",
            height=300
        )
        
        st.plotly_chart(fig, use_container_width=True)

def render_real_time_metrics():
    """Render real-time application metrics."""
    
    st.subheader("⚡ Real-time Application Metrics")
    
    # Get metrics service stats
    if hasattr(st.session_state, 'metrics_service'):
        metrics_data = st.session_state.metrics_service.get_all_metrics()
        performance = metrics_data.get('performance', {})
        
        col1, col2, col3, col4 = st.columns(4)
        
        with col1:
            uptime_seconds = performance.get('uptime_seconds', 0)
            uptime_hours = uptime_seconds / 3600
            st.metric(
                "App Uptime",
                f"{uptime_hours:.1f}h",
                help="Application uptime in hours"
            )
        
        with col2:
            api_success_rate = performance.get('api_success_rate', 0)
            st.metric(
                "API Success Rate",
                f"{api_success_rate:.1f}%",
                help="Percentage of successful API requests"
            )
        
        with col3:
            avg_response_time = performance.get('api_avg_response_time', 0)
            st.metric(
                "Avg Response Time",
                f"{avg_response_time:.3f}s",
                help="Average API response time"
            )
        
        with col4:
            error_rate = performance.get('error_rate', 0)
            st.metric(
                "Error Rate",
                f"{error_rate:.1f}%",
                help="Percentage of failed requests"
            )
    
    # Current session stats
    if hasattr(st.session_state, 'performance_stats'):
        stats = st.session_state.performance_stats
        
        col1, col2, col3 = st.columns(3)
        
        with col1:
            st.metric("Projects Created", stats.get('projects_created', 0))
        
        with col2:
            st.metric("API Calls Today", stats.get('api_calls_today', 0))
        
        with col3:
            st.metric("Errors Encountered", stats.get('errors_encountered', 0))

def render_cache_performance():
    """Render cache performance metrics."""
    
    st.subheader("🗄️ Cache Performance")
    
    if hasattr(st.session_state, 'cache_service'):
        cache = st.session_state.cache_service
        cache_stats = cache.get_stats()
        
        col1, col2, col3, col4 = st.columns(4)
        
        with col1:
            st.metric(
                "Cache Size",
                f"{cache_stats['size']}/{cache_stats['max_size']}",
                help="Current cache entries vs maximum"
            )
        
        with col2:
            st.metric(
                "Hit Rate",
                cache_stats['hit_rate'],
                help="Cache hit percentage"
            )
        
        with col3:
            st.metric(
                "Cache Hits",
                cache_stats['hits'],
                help="Total cache hits"
            )
        
        with col4:
            st.metric(
                "Memory Usage",
                f"{cache_stats['memory_usage_mb']:.2f} MB",
                help="Estimated cache memory usage"
            )
        
        # Cache efficiency over time
        if cache_stats['hits'] + cache_stats['misses'] > 0:
            total_requests = cache_stats['hits'] + cache_stats['misses']
            hit_rate = (cache_stats['hits'] / total_requests) * 100
            
            # Progress bar for hit rate
            st.progress(hit_rate / 100)
            st.caption(f"Cache Hit Rate: {hit_rate:.1f}% ({cache_stats['hits']} hits, {cache_stats['misses']} misses)")
    
    # Cache control buttons
    col1, col2 = st.columns(2)
    
    with col1:
        if st.button("🗑️ Clear Cache"):
            if hasattr(st.session_state, 'cache_service'):
                st.session_state.cache_service.clear()
                st.success("Cache cleared successfully!")
                st.rerun()
    
    with col2:
        if st.button("🔄 Refresh Stats"):
            st.rerun()

def render_memory_usage():
    """Render detailed memory usage breakdown."""
    
    st.subheader("💾 Memory Usage")
    
    # Application memory usage
    if hasattr(st.session_state, 'websocket_client'):
        ws_stats = st.session_state.websocket_client.get_memory_stats()
        
        col1, col2, col3 = st.columns(3)
        
        with col1:
            st.metric(
                "Active Jobs",
                ws_stats['active_jobs'],
                help="Number of jobs with cached data"
            )
        
        with col2:
            st.metric(
                "Active Projects",
                ws_stats['active_projects'],
                help="Number of projects with cached updates"
            )
        
        with col3:
            st.metric(
                "Total Memory Items",
                ws_stats['total_memory_items'],
                help="Total cached items in memory"
            )
    
    # Memory breakdown chart
    if hasattr(st.session_state, 'websocket_client'):
        ws_stats = st.session_state.websocket_client.get_memory_stats()
        
        memory_breakdown = {
            'Job Logs': ws_stats['cached_logs'],
            'Project Updates': ws_stats['cached_updates'],
            'Notifications': ws_stats['notifications'],
            'Message Buffer': ws_stats['buffered_messages']
        }
        
        fig = px.pie(
            values=list(memory_breakdown.values()),
            names=list(memory_breakdown.keys()),
            title="Memory Usage Breakdown"
        )
        
        st.plotly_chart(fig, use_container_width=True)
    
    # Memory cleanup control
    col1, col2 = st.columns(2)
    
    with col1:
        if st.button("🧹 Cleanup Memory"):
            if hasattr(st.session_state, 'websocket_client'):
                st.session_state.websocket_client.cleanup_memory()
                st.success("Memory cleanup completed!")
                st.rerun()
    
    with col2:
        last_cleanup = st.session_state.get('last_memory_cleanup', 0)
        if last_cleanup > 0:
            cleanup_time = datetime.fromtimestamp(last_cleanup).strftime('%H:%M:%S')
            st.caption(f"Last cleanup: {cleanup_time}")

def render_api_performance():
    """Render API performance metrics."""
    
    st.subheader("🔗 API Performance")
    
    if hasattr(st.session_state, 'metrics_service'):
        metrics_data = st.session_state.metrics_service.get_all_metrics()
        timers = metrics_data.get('timers', {})
        
        if timers:
            # API response time distribution
            api_timers = {k: v for k, v in timers.items() if 'api_request_duration' in k}
            
            if api_timers:
                st.markdown("**API Response Time Statistics:**")
                
                for endpoint, stats in api_timers.items():
                    endpoint_name = endpoint.replace('streamlit_app_api_request_duration_', '').replace('_avg', '')
                    
                    col1, col2, col3, col4, col5 = st.columns(5)
                    
                    with col1:
                        st.metric("Avg", f"{stats.get('avg', 0):.3f}s")
                    with col2:
                        st.metric("P50", f"{stats.get('p50', 0):.3f}s")
                    with col3:
                        st.metric("P90", f"{stats.get('p90', 0):.3f}s")
                    with col4:
                        st.metric("P99", f"{stats.get('p99', 0):.3f}s")
                    with col5:
                        st.metric("Count", stats.get('count', 0))
        
        # API error breakdown
        if 'errors' in metrics_data:
            errors = metrics_data['errors']
            api_errors = errors.get('api_errors', {})
            
            if api_errors:
                st.markdown("**API Error Breakdown:**")
                for endpoint, count in api_errors.items():
                    st.write(f"• {endpoint}: {count} errors")

def render_websocket_stats():
    """Render WebSocket connection statistics."""
    
    st.subheader("🌐 WebSocket Statistics")
    
    if hasattr(st.session_state, 'websocket_client'):
        ws_client = st.session_state.websocket_client
        is_connected = ws_client.is_connected()
        
        col1, col2, col3 = st.columns(3)
        
        with col1:
            status = "🟢 Connected" if is_connected else "🔴 Disconnected"
            st.metric(
                "WebSocket Status",
                status,
                help="Current WebSocket connection status"
            )
        
        with col2:
            if hasattr(st.session_state, 'metrics_service'):
                metrics_data = st.session_state.metrics_service.get_all_metrics()
                active_connections = metrics_data.get('activity', {}).get('active_connections', 0)
                st.metric(
                    "Active Connections",
                    active_connections,
                    help="Number of active WebSocket connections"
                )
        
        with col3:
            if hasattr(st.session_state, 'metrics_service'):
                metrics_data = st.session_state.metrics_service.get_all_metrics()
                ws_events = metrics_data.get('activity', {}).get('websocket_events', 0)
                st.metric(
                    "WS Events",
                    ws_events,
                    help="Total WebSocket events processed"
                )
        
        # Connection health
        if is_connected:
            st.success("✅ WebSocket connection is healthy")
        else:
            st.warning("⚠️ WebSocket connection unavailable - using polling fallback")
            
            # Connection test button
            if st.button("🔄 Test Connection"):
                with st.spinner("Testing connection..."):
                    if ws_client.connect():
                        st.success("✅ Connection test successful!")
                    else:
                        st.error("❌ Connection test failed")
        
        # WebSocket controls
        col1, col2 = st.columns(2)
        
        with col1:
            if st.button("🔌 Disconnect"):
                ws_client.disconnect()
                st.info("WebSocket disconnected")
                st.rerun()
        
        with col2:
            if st.button("🔗 Reconnect"):
                with st.spinner("Reconnecting..."):
                    ws_client.connect()
                    st.rerun()

def render_recommendations():
    """Render performance optimization recommendations."""
    
    st.subheader("💡 Performance Recommendations")
    
    recommendations = []
    
    # Check cache performance
    if hasattr(st.session_state, 'cache_service'):
        cache_stats = st.session_state.cache_service.get_stats()
        hit_rate = float(cache_stats['hit_rate'].replace('%', ''))
        
        if hit_rate < 70:
            recommendations.append({
                'issue': 'Low cache hit rate',
                'recommendation': 'Increase cache TTL or cache size to improve performance',
                'priority': 'high'
            })
        
        if cache_stats['size'] > cache_stats['max_size'] * 0.9:
            recommendations.append({
                'issue': 'Cache near capacity',
                'recommendation': 'Consider increasing cache size or cleanup frequency',
                'priority': 'medium'
            })
    
    # Check memory usage
    memory = psutil.virtual_memory()
    if memory.percent > 80:
        recommendations.append({
            'issue': 'High system memory usage',
            'recommendation': 'Close unnecessary applications or increase system memory',
            'priority': 'high'
        })
    
    # Check CPU usage
    cpu_percent = psutil.cpu_percent(interval=1)
    if cpu_percent > 80:
        recommendations.append({
            'issue': 'High CPU usage',
            'recommendation': 'Reduce polling frequency or optimize heavy operations',
            'priority': 'medium'
        })
    
    # Check WebSocket connection
    if hasattr(st.session_state, 'websocket_client'):
        if not st.session_state.websocket_client.is_connected():
            recommendations.append({
                'issue': 'WebSocket disconnected',
                'recommendation': 'Check network connection and backend WebSocket support',
                'priority': 'low'
            })
    
    # Display recommendations
    if recommendations:
        for rec in recommendations:
            priority_color = {
                'high': '🔴',
                'medium': '🟡', 
                'low': '🟢'
            }.get(rec['priority'], '⚪')
            
            st.markdown(f"**{priority_color} {rec['issue']}**")
            st.write(rec['recommendation'])
            st.divider()
    else:
        st.success("🎉 No performance issues detected! Your system is running optimally.")
    
    # Performance tips
    with st.expander("💡 General Performance Tips"):
        st.markdown("""
        **Best Practices for Optimal Performance:**
        
        1. **Cache Management**: Use longer cache TTL for static data, shorter for dynamic data
        2. **Memory Usage**: Regularly clean up old data and monitor memory consumption
        3. **API Calls**: Minimize redundant requests with smart caching
        4. **WebSocket**: Prefer WebSocket over polling for real-time updates
        5. **Page Loading**: Use lazy loading and progressive data loading
        6. **Error Handling**: Implement proper error boundaries to prevent UI crashes
        """)

def get_performance_snapshot() -> Dict[str, Any]:
    """Get a performance snapshot for monitoring."""
    
    snapshot = {
        'timestamp': datetime.now().isoformat(),
        'system': {
            'cpu_percent': psutil.cpu_percent(),
            'memory_percent': psutil.virtual_memory().percent,
            'disk_percent': psutil.disk_usage('/').percent
        }
    }
    
    # Add application metrics if available
    if hasattr(st.session_state, 'metrics_service'):
        snapshot['app_metrics'] = st.session_state.metrics_service.get_all_metrics()
    
    # Add cache stats if available
    if hasattr(st.session_state, 'cache_service'):
        snapshot['cache_stats'] = st.session_state.cache_service.get_stats()
    
    # Add WebSocket stats if available
    if hasattr(st.session_state, 'websocket_client'):
        snapshot['websocket_stats'] = st.session_state.websocket_client.get_memory_stats()
    
    # Add session performance
    if hasattr(st.session_state, 'performance_stats'):
        snapshot['performance_stats'] = st.session_state.performance_stats
    
    return snapshot

def start_performance_monitoring():
    """Start background performance monitoring."""
    
    def monitor_performance():
        while True:
            try:
                snapshot = get_performance_snapshot()
                
                # Store in session state for monitoring
                if 'performance_history' not in st.session_state:
                    st.session_state.performance_history = []
                
                st.session_state.performance_history.append(snapshot)
                
                # Keep only last 100 snapshots
                if len(st.session_state.performance_history) > 100:
                    st.session_state.performance_history = st.session_state.performance_history[-100:]
                
                time.sleep(30)  # Monitor every 30 seconds
                
            except Exception as e:
                st.error(f"Performance monitoring error: {e}")
                time.sleep(60)  # Wait longer on error
    
    # Start monitoring in background thread
    if not hasattr(st.session_state, 'monitoring_thread') or not st.session_state.monitoring_thread.is_alive():
        monitoring_thread = threading.Thread(target=monitor_performance, daemon=True)
        monitoring_thread.start()
        st.session_state.monitoring_thread = monitoring_thread