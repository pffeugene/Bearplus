#!/usr/bin/env python3
"""
Main Streamlit Application for Project Management System

Features:
- Sidebar with system settings (LLM model, agent parameters)
- Central workspace for project creation, monitoring, and history
- Real-time updates via WebSocket with polling fallback
- REST API integration
- Authentication and authorization
- Metrics and monitoring hooks
"""

import streamlit as st
import asyncio
import logging
from typing import Optional
import time
from datetime import datetime

from streamlit_ui.components.sidebar import render_sidebar
from streamlit_ui.components.project_creation import render_project_creation
from streamlit_ui.components.job_monitoring import render_job_monitoring
from streamlit_ui.components.output_review import render_output_review
from streamlit_ui.components.project_history import render_project_history
from streamlit_ui.components.performance_monitoring import render_performance_monitoring
from streamlit_ui.services.auth_service import AuthService
from streamlit_ui.services.rest_client import RESTClient
from streamlit_ui.services.websocket_client import WebSocketClient
from streamlit_ui.services.metrics_service import MetricsService
from streamlit_ui.services.cache_service import get_smart_cache, cache_api_response, cache_data
from streamlit_ui.utils.config import load_config
from streamlit_ui.utils.constants import APP_TITLE, APP_VERSION

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def initialize_session_state():
    """Initialize Streamlit session state variables."""
    
    # Core services
    if 'auth_service' not in st.session_state:
        st.session_state.auth_service = AuthService()
    
    if 'rest_client' not in st.session_state:
        config = load_config()
        st.session_state.rest_client = RESTClient(
            base_url=config.get('backend_url', 'http://localhost:8000'),
            auth_service=st.session_state.auth_service
        )
    
    if 'websocket_client' not in st.session_state:
        st.session_state.websocket_client = WebSocketClient(
            base_url=config.get('backend_url', 'ws://localhost:8000').replace('http', 'ws'),
            auth_service=st.session_state.auth_service
        )
    
    if 'metrics_service' not in st.session_state:
        st.session_state.metrics_service = MetricsService()
    
    if 'cache_service' not in st.session_state:
        st.session_state.cache_service = get_smart_cache()
    
    # UI state
    if 'current_page' not in st.session_state:
        st.session_state.current_page = 'Create Project'
    
    # Data state with optimization
    if 'projects' not in st.session_state:
        st.session_state.projects = []
        st.session_state.projects_loaded = False
    
    if 'active_jobs' not in st.session_state:
        st.session_state.active_jobs = {}
        st.session_state.jobs_loaded = False
    
    # Performance tracking
    if 'performance_stats' not in st.session_state:
        st.session_state.performance_stats = {
            'api_calls_today': 0,
            'projects_created': 0,
            'errors_encountered': 0,
            'avg_response_time': 0.0,
            'cache_hits': 0,
            'cache_misses': 0,
            'memory_usage_mb': 0.0
        }
    
    # Cleanup and monitoring
    if 'last_memory_cleanup' not in st.session_state:
        st.session_state.last_memory_cleanup = time.time()
    
    if 'page_load_times' not in st.session_state:
        st.session_state.page_load_times = {}
    
    # Authentication state
    if 'user_token' not in st.session_state:
        st.session_state.user_token = None
    
    if 'user_info' not in st.session_state:
        st.session_state.user_info = None
    
    # Initialize lazy loading
    if 'lazy_load_initialized' not in st.session_state:
        st.session_state.lazy_load_initialized = True
        initialize_lazy_loading()

def initialize_lazy_loading():
    """Initialize lazy loading for better performance."""
    # Start memory cleanup timer
    if not hasattr(st.session_state, 'cleanup_timer'):
        st.session_state.cleanup_timer = time.time()

def optimize_memory_usage():
    """Optimize memory usage by cleaning up old data."""
    current_time = time.time()
    
    # Run cleanup every 5 minutes
    if current_time - st.session_state.last_memory_cleanup > 300:
        # Clean up WebSocket data
        if hasattr(st.session_state, 'websocket_client'):
            st.session_state.websocket_client.cleanup_memory()
        
        # Clean up cache if too large
        cache = st.session_state.cache_service
        cache_stats = cache.get_stats()
        
        if cache_stats['size'] > cache.max_size * 0.8:  # 80% of max size
            cache.invalidate(pattern='old_')
        
        # Update performance stats
        st.session_state.performance_stats['memory_usage_mb'] = cache_stats['memory_usage_mb']
        
        # Update memory stats from WebSocket
        if hasattr(st.session_state, 'websocket_client'):
            ws_stats = st.session_state.websocket_client.get_memory_stats()
            st.session_state.performance_stats['total_memory_items'] = ws_stats['total_memory_items']
        
        st.session_state.last_memory_cleanup = current_time

@cache_data(ttl=60)  # Cache for 1 minute
def get_optimized_projects():
    """Get projects with caching."""
    try:
        return st.session_state.rest_client.get_projects()
    except:
        return {'success': False, 'data': []}

@cache_data(ttl=30)  # Cache for 30 seconds
def get_optimized_jobs():
    """Get jobs with caching."""
    try:
        return st.session_state.rest_client.get_active_jobs()
    except:
        return {'success': False, 'data': {}}

def authenticate_user():
    """Handle user authentication."""
    
    if not st.session_state.user_token:
        with st.sidebar:
            st.subheader("🔐 Authentication")
            
            # Auth form
            with st.form("auth_form"):
                username = st.text_input("Username", placeholder="Enter username")
                password = st.text_input("Password", type="password", placeholder="Enter password")
                api_key = st.text_input("API Key (optional)", placeholder="Enter API key")
                
                submitted = st.form_submit_button("Login")
                
                if submitted:
                    try:
                        if api_key:
                            # API key authentication
                            auth_result = st.session_state.auth_service.authenticate_with_api_key(api_key)
                        else:
                            # Username/password authentication
                            auth_result = st.session_state.auth_service.authenticate(username, password)
                        
                        if auth_result['success']:
                            st.session_state.user_token = auth_result['token']
                            st.session_state.user_info = auth_result.get('user_info', {})
                            st.success(f"✅ Welcome, {st.session_state.user_info.get('username', 'User')}!")
                            st.rerun()
                        else:
                            st.error(f"❌ Authentication failed: {auth_result['message']}")
                    
                    except Exception as e:
                        logger.error(f"Authentication error: {e}")
                        st.error("❌ Authentication service unavailable")
        
        return False
    
    return True

def handle_websocket_reconnection():
    """Handle WebSocket reconnection logic with fallback to polling and performance optimization."""
    
    try:
        # Try to connect to WebSocket
        if not st.session_state.websocket_client.is_connected():
            with st.spinner("Connecting to real-time updates..."):
                if st.session_state.websocket_client.connect():
                    st.session_state.metrics_service.record_websocket_connection('connect')
                else:
                    st.session_state.metrics_service.record_websocket_connection('error')
        
        # If WebSocket not available, setup polling fallback
        if not st.session_state.websocket_client.is_connected():
            logger.warning("WebSocket unavailable, using polling fallback")
            
            # Setup optimized polling interval
            if 'last_poll_time' not in st.session_state:
                st.session_state.last_poll_time = time.time()
            
            # Dynamic polling interval based on page activity
            current_page = st.session_state.get('current_page', '')
            poll_interval = 10 if current_page != 'Monitor Jobs' else 5  # Faster polling on monitor page
            
            if time.time() - st.session_state.last_poll_time > poll_interval:
                st.session_state.last_poll_time = time.time()
                
                # Use cached data when possible
                try:
                    if current_page == 'Monitor Jobs':
                        # Only fetch detailed job data when on monitoring page
                        job_updates = get_optimized_jobs()
                        if job_updates and job_updates.get('success'):
                            for job_id, job_data in job_updates['data'].items():
                                st.session_state.active_jobs[job_id] = job_data
                                st.session_state.metrics_service.record_job_update()
                            
                            # Only trigger rerender if data actually changed
                            if st.session_state.active_jobs != getattr(st.session_state, 'last_jobs_cache', {}):
                                st.session_state.last_jobs_cache = st.session_state.active_jobs.copy()
                                st.rerun()
                    
                    elif current_page in ['Project History', 'Review Outputs']:
                        # Light polling for other pages
                        response = st.session_state.rest_client.test_connection()
                        if not response['success']:
                            logger.warning(f"Backend connection issue: {response['message']}")
                
                except Exception as e:
                    logger.error(f"Polling error: {e}")
                    st.session_state.performance_stats['errors_encountered'] += 1
    
    except Exception as e:
        logger.error(f"WebSocket connection error: {e}")
        st.session_state.performance_stats['errors_encountered'] += 1

def track_page_performance(page_name: str):
    """Track page load performance."""
    start_time = time.time()
    
    # Store start time in session state
    if 'current_page_start_time' not in st.session_state:
        st.session_state.current_page_start_time = {}
    
    st.session_state.current_page_start_time[page_name] = start_time
    
    # Record metrics
    st.session_state.metrics_service.record_page_view(page_name)
    st.session_state.metrics_service.record_timer(f'page_load_{page_name}', 0.1)  # Placeholder

def complete_page_performance_tracking(page_name: str):
    """Complete page performance tracking."""
    if 'current_page_start_time' in st.session_state and page_name in st.session_state.current_page_start_time:
        load_time = time.time() - st.session_state.current_page_start_time[page_name]
        
        # Record actual load time
        st.session_state.metrics_service.record_timer(f'page_load_{page_name}', load_time)
        
        # Store in page load times for monitoring
        st.session_state.page_load_times[page_name] = load_time
        
        # Clean up
        del st.session_state.current_page_start_time[page_name]
        
        # Log slow pages
        if load_time > 2.0:  # Slower than 2 seconds
            logger.warning(f"Slow page load: {page_name} took {load_time:.2f}s")

def render_main_content():
    """Render the main content area based on current page selection with performance optimization."""
    
    # Page selection
    pages = [
        "Create Project",
        "Monitor Jobs", 
        "Review Outputs",
        "Project History",
        "Admin Actions",
        "Performance"
    ]
    
    st.session_state.current_page = st.session_state.get('current_page', 'Create Project')
    
    # Page navigation with performance optimization
    selected_page = st.selectbox(
        "Navigation",
        pages,
        index=pages.index(st.session_state.current_page),
        key="page_selector",
        help="Select a page to view. Pages load dynamically for better performance."
    )
    
    st.session_state.current_page = selected_page
    
    # Track page performance
    track_page_performance(selected_page)
    
    # Show loading indicator for better UX
    with st.spinner(f"Loading {selected_page}..."):
        # Render selected page content with error handling
        try:
            if selected_page == "Create Project":
                render_project_creation()
            elif selected_page == "Monitor Jobs":
                render_job_monitoring()
            elif selected_page == "Review Outputs":
                render_output_review()
            elif selected_page == "Project History":
                render_project_history()
            elif selected_page == "Admin Actions":
                render_admin_actions()
            elif selected_page == "Performance":
                render_performance_monitoring()
            
            # Complete performance tracking
            complete_page_performance_tracking(selected_page)
            
            # Show page load time for development
            if selected_page in st.session_state.page_load_times:
                load_time = st.session_state.page_load_times[selected_page]
                if load_time > 1.0:  # Only show if slow
                    st.caption(f"⚡ Page loaded in {load_time:.2f}s")
        
        except Exception as e:
            logger.error(f"Error rendering page {selected_page}: {e}")
            st.error(f"❌ Error loading {selected_page} page. Please try again.")
            st.exception(e)  # Show detailed error for development
            st.session_state.performance_stats['errors_encountered'] += 1

def render_admin_actions():
    """Render admin actions page."""
    
    st.header("🔧 Admin Actions")
    
    with st.expander("Batch Operations"):
        col1, col2 = st.columns(2)
        
        with col1:
            st.subheader("Batch Project Launch")
            
            with st.form("batch_launch_form"):
                project_briefs = st.text_area(
                    "Project Briefs (one per line)",
                    height=150,
                    placeholder="Project 1: Create a web app...\nProject 2: Build a mobile app..."
                )
                
                batch_priority = st.selectbox(
                    "Priority Level",
                    ["Low", "Normal", "High", "Critical"],
                    index=1
                )
                
                submitted = st.form_submit_button("Launch Batch")
                
                if submitted and project_briefs.strip():
                    try:
                        # Parse briefs and create batch request
                        briefs = [brief.strip() for brief in project_briefs.split('\n') if brief.strip()]
                        
                        batch_result = st.session_state.rest_client.launch_batch_projects(
                            project_briefs=briefs,
                            priority=batch_priority
                        )
                        
                        if batch_result['success']:
                            st.success(f"🚀 Launched {len(briefs)} projects successfully!")
                            st.session_state.metrics_service.record_batch_operation()
                        else:
                            st.error(f"❌ Batch launch failed: {batch_result['message']}")
                    
                    except Exception as e:
                        st.error(f"❌ Batch launch error: {str(e)}")
        
        with col2:
            st.subheader("System Management")
            
            if st.button("🔄 Clear All Caches"):
                try:
                    result = st.session_state.rest_client.clear_all_caches()
                    if result['success']:
                        st.success("✅ Caches cleared successfully!")
                    else:
                        st.warning(f"⚠️ Cache clear failed: {result['message']}")
                except Exception as e:
                    st.error(f"❌ Cache clear error: {str(e)}")
            
            if st.button("📊 Generate System Report"):
                try:
                    report = st.session_state.rest_client.generate_system_report()
                    if report['success']:
                        st.success("📋 System report generated!")
                        
                        # Display report summary
                        with st.expander("Report Summary"):
                            st.json(report['data'])
                    else:
                        st.error(f"❌ Report generation failed: {report['message']}")
                except Exception as e:
                    st.error(f"❌ Report generation error: {str(e)}")
            
            if st.button("🧹 Cleanup Old Projects"):
                try:
                    cutoff_days = st.number_input("Cutoff days", min_value=7, max_value=365, value=30)
                    
                    if st.button("Confirm Cleanup"):
                        result = st.session_state.rest_client.cleanup_old_projects(cutoff_days)
                        if result['success']:
                            st.success(f"🧹 Cleaned up {result['cleaned_count']} old projects!")
                        else:
                            st.error(f"❌ Cleanup failed: {result['message']}")
                except Exception as e:
                    st.error(f"❌ Cleanup error: {str(e)}")
    
    with st.expander("Error Monitoring"):
        st.subheader("Recent Errors")
        
        try:
            errors = st.session_state.rest_client.get_recent_errors(limit=50)
            
            if errors:
                for error in errors:
                    with st.expander(f"❌ {error['timestamp']} - {error['type']}"):
                        st.code(error['message'])
                        st.text(f"Project: {error.get('project_id', 'N/A')}")
                        if 'stack_trace' in error:
                            st.text("Stack Trace:")
                            st.code(error['stack_trace'])
            else:
                st.info("No recent errors found.")
        
        except Exception as e:
            st.error(f"Error loading recent errors: {str(e)}")

def main():
    """Main Streamlit application entry point."""
    
    # Set page config
    st.set_page_config(
        page_title=f"{APP_TITLE} v{APP_VERSION}",
        page_icon="🚀",
        layout="wide",
        initial_sidebar_state="expanded"
    )
    
    # Hide Streamlit menu and footer
    st.markdown("""
        <style>
            MainMenu {visibility: hidden;}
            footer {visibility: hidden;}
            .stDeployButton {visibility: hidden;}
        </style>
    """, unsafe_allow_html=True)
    
    # Initialize session state
    initialize_session_state()
    
    # Show header
    col1, col2, col3 = st.columns([1, 2, 1])
    with col2:
        st.title(f"🚀 {APP_TITLE}")
        st.markdown(f"**Version {APP_VERSION}** - Project Management & Generation System")
    
    # Authenticate user
    if not authenticate_user():
        st.info("👆 Please authenticate to access the application")
        st.stop()
    
    # Render sidebar settings
    render_sidebar()
    
    # Handle real-time connections
    handle_websocket_reconnection()
    
    # Optimize memory usage periodically
    optimize_memory_usage()
    
    # Render main content
    render_main_content()
    
    # Show connection status
    with st.sidebar:
        st.divider()
        st.subheader("🔗 Connection Status")
        
        # WebSocket status
        if st.session_state.websocket_client.is_connected():
            st.success("🟢 Real-time updates active")
        else:
            st.warning("🟡 Using polling mode")
        
        # User info
        if st.session_state.user_info:
            st.text(f"👤 {st.session_state.user_info.get('username', 'User')}")
            st.text(f"🔑 Token: {'✓' if st.session_state.user_token else '✗'}")
    
    # Record metrics on app load
    st.session_state.metrics_service.record_app_start()

if __name__ == "__main__":
    main()