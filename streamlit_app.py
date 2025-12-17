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
from streamlit_ui.services.auth_service import AuthService
from streamlit_ui.services.rest_client import RESTClient
from streamlit_ui.services.websocket_client import WebSocketClient
from streamlit_ui.services.metrics_service import MetricsService
from streamlit_ui.utils.config import load_config
from streamlit_ui.utils.constants import APP_TITLE, APP_VERSION

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def initialize_session_state():
    """Initialize Streamlit session state variables."""
    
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
    
    if 'current_page' not in st.session_state:
        st.session_state.current_page = 'Create Project'
    
    if 'projects' not in st.session_state:
        st.session_state.projects = []
    
    if 'active_jobs' not in st.session_state:
        st.session_state.active_jobs = {}
    
    if 'user_token' not in st.session_state:
        st.session_state.user_token = None
    
    if 'user_info' not in st.session_state:
        st.session_state.user_info = None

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
    """Handle WebSocket reconnection logic with fallback to polling."""
    
    try:
        # Try to connect to WebSocket
        if not st.session_state.websocket_client.is_connected():
            with st.spinner("Connecting to real-time updates..."):
                st.session_state.websocket_client.connect()
        
        # If WebSocket not available, setup polling fallback
        if not st.session_state.websocket_client.is_connected():
            logger.warning("WebSocket unavailable, using polling fallback")
            
            # Setup polling interval
            if 'last_poll_time' not in st.session_state:
                st.session_state.last_poll_time = time.time()
            
            # Poll every 5 seconds
            if time.time() - st.session_state.last_poll_time > 5:
                st.session_state.last_poll_time = time.time()
                
                # Fetch job updates via REST API
                try:
                    job_updates = st.session_state.rest_client.get_active_jobs()
                    if job_updates:
                        for job_id, job_data in job_updates.items():
                            st.session_state.active_jobs[job_id] = job_data
                            st.session_state.metrics_service.record_job_update()
                        
                        st.rerun()
                
                except Exception as e:
                    logger.error(f"Polling error: {e}")
    
    except Exception as e:
        logger.error(f"WebSocket connection error: {e}")

def render_main_content():
    """Render the main content area based on current page selection."""
    
    # Page selection
    pages = [
        "Create Project",
        "Monitor Jobs", 
        "Review Outputs",
        "Project History",
        "Admin Actions"
    ]
    
    st.session_state.current_page = st.session_state.get('current_page', 'Create Project')
    
    # Page navigation
    selected_page = st.selectbox(
        "Navigation",
        pages,
        index=pages.index(st.session_state.current_page),
        key="page_selector"
    )
    
    st.session_state.current_page = selected_page
    
    # Track page view metrics
    st.session_state.metrics_service.record_page_view(selected_page)
    
    # Render selected page content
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
    
    except Exception as e:
        logger.error(f"Error rendering page {selected_page}: {e}")
        st.error(f"Error loading {selected_page} page. Please try again.")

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