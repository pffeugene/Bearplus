"""
Job monitoring component for tracking active jobs with real-time progress bars and logs.
"""

import streamlit as st
import logging
from datetime import datetime, timedelta
from typing import Dict, Any, List, Optional
import time
import json

from streamlit_ui.utils.constants import (
    UI_ICONS, JOB_STATUS, RETRY_CONFIG
)

logger = logging.getLogger(__name__)

def render_job_monitoring():
    """Render the job monitoring interface."""
    
    st.header(f"{UI_ICONS['job']} Job Monitoring")
    
    # Job controls
    col1, col2, col3, col4 = st.columns([1, 1, 1, 2])
    
    with col1:
        if st.button("🔄 Refresh", help="Refresh job list"):
            st.rerun()
    
    with col2:
        if st.button("▶️ Start All", help="Start all pending jobs"):
            start_all_jobs()
    
    with col3:
        if st.button("⏸️ Pause All", help="Pause all running jobs"):
            pause_all_jobs()
    
    with col4:
        job_filter = st.selectbox(
            "Filter Jobs",
            options=["All", "Running", "Completed", "Failed", "Pending"],
            index=0,
            help="Filter jobs by status"
        )
    
    # Get current jobs
    jobs = get_active_jobs()
    
    if not jobs:
        st.info(f"{UI_ICONS['info']} No active jobs found. Create a project to see jobs here.")
        return
    
    # Filter jobs based on selection
    if job_filter != "All":
        jobs = [job for job in jobs if job.get('status', '').lower() == job_filter.lower()]
    
    # Display jobs
    st.subheader(f"Active Jobs ({len(jobs)})")
    
    for job in jobs:
        render_job_card(job)
    
    # Real-time updates section
    st.divider()
    render_realtime_updates()

def render_job_card(job: Dict[str, Any]) -> None:
    """
    Render a single job card with progress, logs, and controls.
    
    Args:
        job: Job data dictionary
    """
    
    job_id = job.get('id', 'unknown')
    job_name = job.get('name', f'Job {job_id[:8]}')
    status = job.get('status', 'unknown')
    progress = job.get('progress', 0)
    created_at = job.get('created_at', '')
    
    # Job card container
    with st.container():
        
        # Job header
        col1, col2, col3, col4 = st.columns([3, 1, 1, 1])
        
        with col1:
            status_icon = get_status_icon(status)
            st.markdown(f"**{status_icon} {job_name}**")
            if created_at:
                created_time = datetime.fromisoformat(created_at.replace('Z', '+00:00'))
                st.caption(f"Created: {created_time.strftime('%Y-%m-%d %H:%M:%S')}")
        
        with col2:
            # Status badge
            status_color = get_status_color(status)
            st.markdown(
                f'<span style="background-color: {status_color}; color: white; padding: 2px 8px; '
                f'border-radius: 12px; font-size: 0.8em;">{status.upper()}</span>',
                unsafe_allow_html=True
            )
        
        with col3:
            # Progress percentage
            st.metric("Progress", f"{progress}%")
        
        with col4:
            # Job controls
            job_controls(job)
        
        # Progress bar
        progress_bar = st.progress(progress / 100)
        
        # Job details
        with st.expander(f"Job Details & Logs", expanded=False):
            render_job_details(job)

def job_controls(job: Dict[str, Any]) -> None:
    """
    Render job control buttons.
    
    Args:
        job: Job data dictionary
    """
    
    job_id = job.get('id')
    status = job.get('status', 'unknown')
    
    col1, col2, col3 = st.columns(3)
    
    with col1:
        if status.lower() == 'pending':
            if st.button("▶️", key=f"start_{job_id}", help="Start job"):
                start_job(job_id)
    
    with col2:
        if status.lower() == 'running':
            if st.button("⏸️", key=f"pause_{job_id}", help="Pause job"):
                pause_job(job_id)
    
    with col3:
        if status.lower() in ['running', 'paused', 'pending']:
            if st.button("⏹️", key=f"cancel_{job_id}", help="Cancel job"):
                cancel_job(job_id)

def render_job_details(job: Dict[str, Any]) -> None:
    """
    Render detailed job information and logs.
    
    Args:
        job: Job data dictionary
    """
    
    job_id = job.get('id', 'unknown')
    
    # Job metadata
    col1, col2 = st.columns(2)
    
    with col1:
        st.markdown("**Job Information**")
        job_info = {
            'ID': job_id,
            'Name': job.get('name', 'Unknown'),
            'Status': job.get('status', 'Unknown'),
            'Progress': f"{job.get('progress', 0)}%",
            'Priority': job.get('priority', 'Normal'),
            'Created': job.get('created_at', 'Unknown'),
            'Updated': job.get('updated_at', 'Unknown'),
            'Estimated Completion': job.get('estimated_completion', 'Unknown')
        }
        st.json(job_info)
    
    with col2:
        # Task breakdown
        st.markdown("**Task Breakdown**")
        tasks = job.get('tasks', [])
        if tasks:
            for i, task in enumerate(tasks, 1):
                task_name = task.get('name', f'Task {i}')
                task_status = task.get('status', 'pending')
                task_progress = task.get('progress', 0)
                task_icon = get_status_icon(task_status)
                
                st.write(f"{task_icon} {task_name}: {task_progress}% ({task_status})")
        else:
            st.info("No task breakdown available")
    
    # Recent logs
    st.markdown("**Recent Logs**")
    
    logs_container = st.container()
    
    # Get logs from WebSocket or REST API
    logs = get_job_logs(job_id)
    
    if logs:
        # Display logs with auto-scroll
        log_text = "\n".join([f"[{log.get('timestamp', '')}] {log.get('level', 'INFO')}: {log.get('message', '')}" 
                             for log in logs[-50:]])  # Last 50 logs
        
        log_display = st.text_area(
            "Log Output",
            value=log_text,
            height=200,
            key=f"logs_{job_id}",
            disabled=True
        )
        
        # Auto-scroll checkbox
        if st.checkbox("Auto-scroll to latest", key=f"autoscroll_{job_id}"):
            st.session_state[f"logs_{job_id}"] = log_text
    
    else:
        st.info("No logs available yet")
    
    # Download logs button
    if logs:
        log_json = json.dumps(logs, indent=2)
        st.download_button(
            label="📥 Download Logs",
            data=log_json,
            file_name=f"job_{job_id}_logs.json",
            mime="application/json"
        )

def get_active_jobs() -> List[Dict[str, Any]]:
    """
    Get list of active jobs from session state or API.
    
    Returns:
        List of job dictionaries
    """
    
    try:
        # Try to get jobs from session state first
        if hasattr(st.session_state, 'active_jobs') and st.session_state.active_jobs:
            return list(st.session_state.active_jobs.values())
        
        # Fallback to API call
        response = st.session_state.rest_client.get_active_jobs()
        
        if response['success']:
            jobs = list(response['data'].values())
            
            # Cache in session state
            if not hasattr(st.session_state, 'active_jobs'):
                st.session_state.active_jobs = {}
            
            for job in jobs:
                st.session_state.active_jobs[job['id']] = job
            
            return jobs
        
    except Exception as e:
        logger.error(f"Error fetching active jobs: {e}")
        
        # Return cached jobs if available
        if hasattr(st.session_state, 'active_jobs'):
            return list(st.session_state.active_jobs.values())
    
    return []

def get_job_logs(job_id: str) -> List[Dict[str, Any]]:
    """
    Get logs for a specific job.
    
    Args:
        job_id: ID of the job
        
    Returns:
        List of log entries
    """
    
    try:
        # Try WebSocket first for real-time logs
        if st.session_state.websocket_client.is_connected():
            # Subscribe to job logs channel
            websocket_logs = st.session_state.websocket_client.get_job_logs(job_id)
            if websocket_logs:
                return websocket_logs
        
        # Fallback to REST API
        response = st.session_state.rest_client.get_job_logs(job_id)
        
        if response['success']:
            return response['data']
        
    except Exception as e:
        logger.error(f"Error fetching logs for job {job_id}: {e}")
    
    return []

def start_job(job_id: str) -> None:
    """
    Start a specific job.
    
    Args:
        job_id: ID of the job to start
    """
    
    try:
        response = st.session_state.rest_client.start_job(job_id)
        
        if response['success']:
            st.success(f"✅ Job started successfully")
            st.session_state.metrics_service.record_job_action('start')
            st.rerun()
        else:
            st.error(f"❌ Failed to start job: {response['message']}")
    
    except Exception as e:
        logger.error(f"Error starting job {job_id}: {e}")
        st.error(f"❌ Failed to start job: {str(e)}")

def pause_job(job_id: str) -> None:
    """
    Pause a specific job.
    
    Args:
        job_id: ID of the job to pause
    """
    
    try:
        response = st.session_state.rest_client.pause_job(job_id)
        
        if response['success']:
            st.success(f"⏸️ Job paused successfully")
            st.session_state.metrics_service.record_job_action('pause')
            st.rerun()
        else:
            st.error(f"❌ Failed to pause job: {response['message']}")
    
    except Exception as e:
        logger.error(f"Error pausing job {job_id}: {e}")
        st.error(f"❌ Failed to pause job: {str(e)}")

def cancel_job(job_id: str) -> None:
    """
    Cancel a specific job.
    
    Args:
        job_id: ID of the job to cancel
    """
    
    if st.session_state.get(f"confirm_cancel_{job_id}", False):
        try:
            response = st.session_state.rest_client.cancel_job(job_id)
            
            if response['success']:
                st.success(f"⏹️ Job cancelled successfully")
                st.session_state.metrics_service.record_job_action('cancel')
                st.rerun()
            else:
                st.error(f"❌ Failed to cancel job: {response['message']}")
        
        except Exception as e:
            logger.error(f"Error cancelling job {job_id}: {e}")
            st.error(f"❌ Failed to cancel job: {str(e)}")
        
        # Clear confirmation state
        st.session_state[f"confirm_cancel_{job_id}"] = False
    
    else:
        # Show confirmation button
        if st.button(f"⚠️ Confirm Cancel", key=f"confirm_{job_id}"):
            st.session_state[f"confirm_cancel_{job_id}"] = True
            st.rerun()

def start_all_jobs() -> None:
    """Start all pending jobs."""
    
    jobs = get_active_jobs()
    pending_jobs = [job for job in jobs if job.get('status', '').lower() == 'pending']
    
    if not pending_jobs:
        st.info("No pending jobs to start")
        return
    
    success_count = 0
    failed_jobs = []
    
    for job in pending_jobs:
        try:
            start_job(job['id'])
            success_count += 1
            time.sleep(0.1)  # Small delay to avoid overwhelming the API
        except Exception as e:
            failed_jobs.append(job.get('name', job['id']))
            logger.error(f"Failed to start job {job['id']}: {e}")
    
    if success_count > 0:
        st.success(f"✅ Started {success_count} jobs successfully")
    
    if failed_jobs:
        st.warning(f"⚠️ Failed to start {len(failed_jobs)} jobs: {', '.join(failed_jobs)}")

def pause_all_jobs() -> None:
    """Pause all running jobs."""
    
    jobs = get_active_jobs()
    running_jobs = [job for job in jobs if job.get('status', '').lower() == 'running']
    
    if not running_jobs:
        st.info("No running jobs to pause")
        return
    
    success_count = 0
    failed_jobs = []
    
    for job in running_jobs:
        try:
            pause_job(job['id'])
            success_count += 1
            time.sleep(0.1)
        except Exception as e:
            failed_jobs.append(job.get('name', job['id']))
            logger.error(f"Failed to pause job {job['id']}: {e}")
    
    if success_count > 0:
        st.success(f"⏸️ Paused {success_count} jobs successfully")
    
    if failed_jobs:
        st.warning(f"⚠️ Failed to pause {len(failed_jobs)} jobs: {', '.join(failed_jobs)}")

def render_realtime_updates() -> None:
    """Render real-time updates section."""
    
    st.subheader(f"{UI_ICONS['loading']} Real-time Updates")
    
    col1, col2 = st.columns(2)
    
    with col1:
        # WebSocket status
        if st.session_state.websocket_client.is_connected():
            st.success("🟢 WebSocket Connected")
            st.caption("Real-time updates active")
        else:
            st.warning("🟡 Polling Mode")
            st.caption("Using periodic API polling for updates")
            
            # Force refresh button
            if st.button("🔄 Force Update"):
                update_all_jobs()
    
    with col2:
        # Update statistics
        if 'update_stats' not in st.session_state:
            st.session_state.update_stats = {
                'total_updates': 0,
                'last_update': None,
                'failed_updates': 0
            }
        
        stats = st.session_state.update_stats
        st.metric("Total Updates", stats['total_updates'])
        st.metric("Failed Updates", stats['failed_updates'])
        
        if stats['last_update']:
            last_update_time = datetime.fromisoformat(stats['last_update'])
            st.caption(f"Last update: {last_update_time.strftime('%H:%M:%S')}")
    
    # Live log stream
    st.markdown("**Live Log Stream**")
    
    if st.session_state.websocket_client.is_connected():
        st.info("📡 Receiving real-time logs via WebSocket")
    else:
        st.info("📡 Receiving logs via polling")
    
    # Log stream container
    log_stream = st.empty()
    
    # Get recent logs from all jobs
    all_logs = get_recent_logs_from_all_jobs()
    
    if all_logs:
        # Display latest 10 log entries
        latest_logs = all_logs[-10:]
        log_text = "\n".join([
            f"[{log.get('timestamp', '')}] {log.get('job_name', 'Unknown')}: {log.get('message', '')}"
            for log in latest_logs
        ])
        
        log_stream.text_area(
            "Live Logs",
            value=log_text,
            height=150,
            disabled=True
        )
    else:
        log_stream.info("No recent logs available")

def get_recent_logs_from_all_jobs() -> List[Dict[str, Any]]:
    """
    Get recent logs from all active jobs.
    
    Returns:
        List of recent log entries
    """
    
    all_logs = []
    jobs = get_active_jobs()
    
    for job in jobs:
        job_logs = get_job_logs(job['id'])
        for log in job_logs[-5:]:  # Last 5 logs per job
            log['job_name'] = job.get('name', 'Unknown')
            all_logs.append(log)
    
    # Sort by timestamp
    all_logs.sort(key=lambda x: x.get('timestamp', ''), reverse=True)
    
    return all_logs

def update_all_jobs() -> None:
    """Update all job statuses and progress."""
    
    try:
        response = st.session_state.rest_client.get_active_jobs()
        
        if response['success']:
            # Update session state
            if not hasattr(st.session_state, 'active_jobs'):
                st.session_state.active_jobs = {}
            
            st.session_state.active_jobs = response['data']
            
            # Update statistics
            if 'update_stats' not in st.session_state:
                st.session_state.update_stats = {
                    'total_updates': 0,
                    'last_update': None,
                    'failed_updates': 0
                }
            
            stats = st.session_state.update_stats
            stats['total_updates'] += 1
            stats['last_update'] = datetime.now().isoformat()
            
            st.rerun()
        
        else:
            # Update failed statistics
            if 'update_stats' in st.session_state:
                st.session_state.update_stats['failed_updates'] += 1
    
    except Exception as e:
        logger.error(f"Error updating jobs: {e}")
        if 'update_stats' in st.session_state:
            st.session_state.update_stats['failed_updates'] += 1

def get_status_icon(status: str) -> str:
    """
    Get status icon for job status.
    
    Args:
        status: Job status string
        
    Returns:
        Status icon emoji
    """
    
    status_icons = {
        'pending': '⏳',
        'running': '🔄',
        'completed': '✅',
        'failed': '❌',
        'cancelled': '⏹️',
        'paused': '⏸️'
    }
    
    return status_icons.get(status.lower(), '❓')

def get_status_color(status: str) -> str:
    """
    Get status color for job status.
    
    Args:
        status: Job status string
        
    Returns:
        CSS color code
    """
    
    status_colors = {
        'pending': '#ffa500',  # Orange
        'running': '#1f77b4',  # Blue
        'completed': '#2ca02c',  # Green
        'failed': '#d62728',    # Red
        'cancelled': '#7f7f7f', # Gray
        'paused': '#ff7f0e'     # Orange
    }
    
    return status_colors.get(status.lower(), '#7f7f7f')

# Auto-refresh mechanism
def setup_auto_refresh():
    """Setup automatic refresh for job monitoring."""
    
    # Auto-refresh every 5 seconds when on job monitoring page
    if st.session_state.get('current_page') == 'Monitor Jobs':
        if 'last_auto_refresh' not in st.session_state:
            st.session_state.last_auto_refresh = time.time()
        
        last_refresh = st.session_state.last_auto_refresh
        current_time = time.time()
        
        if current_time - last_refresh > 5:  # 5 second interval
            st.session_state.last_auto_refresh = current_time
            st.rerun()

# Call auto-refresh setup
setup_auto_refresh()