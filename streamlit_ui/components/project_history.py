"""
Project history component for browsing past projects with filters and search.
"""

import streamlit as st
import logging
from datetime import datetime, timedelta
from typing import Dict, Any, List, Optional
import json

from streamlit_ui.utils.constants import (
    UI_ICONS, PROJECT_STATUS, PRIORITY_LEVELS, PAGINATION
)

logger = logging.getLogger(__name__)

def render_project_history():
    """Render the project history interface."""
    
    st.header(f"{UI_ICONS['history']} Project History")
    
    # Search and filter controls
    render_search_and_filters()
    
    # Get filtered projects
    projects = get_filtered_projects()
    
    # Display project statistics
    render_project_statistics(projects)
    
    # Pagination controls
    total_projects = len(projects)
    page_size = st.session_state.get('history_page_size', PAGINATION['HISTORY_PAGE_SIZE'])
    
    if total_projects > page_size:
        st.info(f"Showing {min(page_size, total_projects)} of {total_projects} projects")
        
        # Pagination
        current_page = st.session_state.get('history_current_page', 0)
        total_pages = (total_projects + page_size - 1) // page_size
        
        col1, col2, col3 = st.columns([1, 2, 1])
        
        with col1:
            if st.button("⬅️ Previous") and current_page > 0:
                st.session_state.history_current_page = current_page - 1
                st.rerun()
        
        with col2:
            st.markdown(f"Page {current_page + 1} of {total_pages}")
        
        with col3:
            if st.button("Next ➡️") and current_page < total_pages - 1:
                st.session_state.history_current_page = current_page + 1
                st.rerun()
        
        # Slice projects for current page
        start_idx = current_page * page_size
        end_idx = start_idx + page_size
        projects = projects[start_idx:end_idx]
    
    # Display projects
    if projects:
        render_projects_list(projects)
    else:
        st.info(f"{UI_ICONS['info']} No projects found matching your criteria.")

def render_search_and_filters():
    """Render search and filter controls."""
    
    st.subheader("🔍 Search & Filters")
    
    col1, col2, col3, col4 = st.columns(4)
    
    with col1:
        # Search query
        search_query = st.text_input(
            "Search Projects",
            placeholder="Search by name or description",
            help="Search in project names and descriptions"
        )
    
    with col2:
        # Status filter
        status_options = ["All"] + list(PROJECT_STATUS.keys())
        selected_status = st.selectbox(
            "Status Filter",
            options=status_options,
            index=0
        )
    
    with col3:
        # Priority filter
        priority_options = ["All"] + PRIORITY_LEVELS
        selected_priority = st.selectbox(
            "Priority Filter",
            options=priority_options,
            index=0
        )
    
    with col4:
        # Date range
        date_filter = st.selectbox(
            "Date Range",
            options=["All Time", "Today", "This Week", "This Month", "Custom"],
            index=0
        )
    
    # Additional filters in second row
    col1, col2, col3, col4 = st.columns(4)
    
    with col1:
        # Created by filter
        created_by = st.text_input(
            "Created By",
            placeholder="Username",
            help="Filter by project creator"
        )
    
    with col2:
        # Output type filter
        output_types = ["All", "PRD", "Architecture", "Code Bundle", "Design Assets", "Documentation"]
        selected_output_type = st.selectbox(
            "Output Type",
            options=output_types,
            index=0
        )
    
    with col3:
        # Minimum progress filter
        min_progress = st.slider(
            "Min Progress (%)",
            min_value=0,
            max_value=100,
            value=0,
            help="Show projects with at least this progress"
        )
    
    with col4:
        # Project tags filter
        tags_filter = st.text_input(
            "Tags",
            placeholder="tag1, tag2",
            help="Filter by project tags"
        )
    
    # Update session state with filters
    st.session_state.history_filters = {
        'search_query': search_query,
        'status': selected_status,
        'priority': selected_priority,
        'date_range': date_filter,
        'created_by': created_by,
        'output_type': selected_output_type,
        'min_progress': min_progress,
        'tags': tags_filter
    }
    
    # Clear filters button
    col1, col2 = st.columns([1, 5])
    with col1:
        if st.button("🔄 Clear Filters"):
            if 'history_filters' in st.session_state:
                del st.session_state.history_filters
            st.rerun()

def render_project_statistics(projects: List[Dict[str, Any]]) -> None:
    """
    Render project statistics overview.
    
    Args:
        projects: List of projects to analyze
    """
    
    if not projects:
        return
    
    st.subheader("📊 Project Statistics")
    
    # Calculate statistics
    total_projects = len(projects)
    status_counts = {}
    priority_counts = {}
    avg_progress = 0
    total_outputs = 0
    
    for project in projects:
        status = project.get('status', 'unknown')
        priority = project.get('priority', 'unknown')
        progress = project.get('progress', 0)
        outputs = project.get('outputs', [])
        
        status_counts[status] = status_counts.get(status, 0) + 1
        priority_counts[priority] = priority_counts.get(priority, 0) + 1
        avg_progress += progress
        total_outputs += len(outputs)
    
    avg_progress = avg_progress / total_projects if total_projects > 0 else 0
    
    # Display statistics in columns
    col1, col2, col3, col4, col5 = st.columns(5)
    
    with col1:
        st.metric("Total Projects", total_projects)
    
    with col2:
        st.metric("Average Progress", f"{avg_progress:.1f}%")
    
    with col3:
        st.metric("Total Outputs", total_outputs)
    
    with col4:
        # Most common status
        most_common_status = max(status_counts.items(), key=lambda x: x[1])[0] if status_counts else "None"
        st.metric("Most Common Status", most_common_status)
    
    with col5:
        # Most common priority
        most_common_priority = max(priority_counts.items(), key=lambda x: x[1])[0] if priority_counts else "None"
        st.metric("Most Common Priority", most_common_priority)
    
    # Status distribution
    if status_counts:
        st.markdown("**Status Distribution:**")
        status_cols = st.columns(len(status_counts))
        
        for i, (status, count) in enumerate(status_counts.items()):
            with status_cols[i]:
                percentage = (count / total_projects) * 100
                st.markdown(f"**{status}:** {count} ({percentage:.1f}%)")

def render_projects_list(projects: List[Dict[str, Any]]) -> None:
    """
    Render the list of projects.
    
    Args:
        projects: List of project dictionaries
    """
    
    st.subheader(f"📋 Projects ({len(projects)})")
    
    # Toggle between list and table view
    view_mode = st.radio(
        "View Mode",
        options=["List", "Table"],
        horizontal=True
    )
    
    if view_mode == "List":
        render_projects_as_list(projects)
    else:
        render_projects_as_table(projects)

def render_projects_as_list(projects: List[Dict[str, Any]]) -> None:
    """
    Render projects as a list of expandable cards.
    
    Args:
        projects: List of project dictionaries
    """
    
    for project in projects:
        render_project_card(project)

def render_project_card(project: Dict[str, Any]) -> None:
    """
    Render a single project card.
    
    Args:
        project: Project data dictionary
    """
    
    project_id = project.get('id', 'unknown')
    project_name = project.get('name', 'Unknown Project')
    status = project.get('status', 'unknown')
    priority = project.get('priority', 'unknown')
    progress = project.get('progress', 0)
    outputs = project.get('outputs', [])
    
    # Create expandable card
    with st.expander(f"{get_status_icon(status)} {project_name} - {progress}%", expanded=False):
        
        col1, col2 = st.columns([2, 1])
        
        with col1:
            # Project details
            st.markdown(f"**Project ID:** {project_id}")
            st.markdown(f"**Description:** {project.get('brief', 'No description')[:200]}...")
            
            # Tags
            tags = project.get('tags', [])
            if tags:
                tag_strs = [f"`{tag}`" for tag in tags]
                st.markdown(f"**Tags:** {' '.join(tag_strs)}")
            
            # Timestamps
            if project.get('created_at'):
                created_time = datetime.fromisoformat(project['created_at'])
                st.caption(f"Created: {created_time.strftime('%Y-%m-%d %H:%M:%S')}")
            
            if project.get('updated_at'):
                updated_time = datetime.fromisoformat(project['updated_at'])
                st.caption(f"Updated: {updated_time.strftime('%Y-%m-%d %H:%M:%S')}")
        
        with col2:
            # Quick stats
            st.metric("Progress", f"{progress}%")
            st.metric("Outputs", len(outputs))
            
            # Status and priority
            status_color = get_status_color(status)
            st.markdown(
                f'<span style="background-color: {status_color}; color: white; padding: 2px 8px; '
                f'border-radius: 12px; font-size: 0.8em;">{status.upper()}</span>',
                unsafe_allow_html=True
            )
            
            # Priority indicator
            priority_color = get_priority_color(priority)
            st.markdown(
                f'<span style="background-color: {priority_color}; color: white; padding: 2px 8px; '
                f'border-radius: 12px; font-size: 0.8em;">{priority.upper()}</span>',
                unsafe_allow_html=True
            )
        
        # Progress bar
        st.progress(progress / 100)
        
        # Outputs summary
        if outputs:
            st.markdown("**Outputs:**")
            
            output_types = {}
            for output in outputs:
                output_type = output.get('type', 'Unknown')
                output_status = output.get('status', 'unknown')
                
                if output_type not in output_types:
                    output_types[output_type] = {'completed': 0, 'failed': 0, 'pending': 0}
                
                output_types[output_type][output_status] = output_types[output_type].get(output_status, 0) + 1
            
            for output_type, status_counts in output_types.items():
                total = sum(status_counts.values())
                completed = status_counts.get('completed', 0)
                failed = status_types.get('failed', 0)
                pending = status_counts.get('pending', 0)
                
                st.write(f"• **{output_type}:** {completed} completed, {failed} failed, {pending} pending")
        
        # Actions
        render_project_actions(project)

def render_project_actions(project: Dict[str, Any]) -> None:
    """
    Render actions for a project.
    
    Args:
        project: Project data dictionary
    """
    
    project_id = project.get('id')
    
    col1, col2, col3, col4, col5 = st.columns(5)
    
    with col1:
        if st.button("👁️ View", key=f"view_{project_id}"):
            st.session_state[f"show_project_{project_id}"] = not st.session_state.get(f"show_project_{project_id}", False)
    
    with col2:
        if st.button("✏️ Edit", key=f"edit_{project_id}"):
            edit_project(project_id)
    
    with col3:
        if st.button("▶️ Resume", key=f"resume_{project_id}"):
            resume_project(project_id)
    
    with col4:
        if st.button("📋 Duplicate", key=f"duplicate_{project_id}"):
            duplicate_project(project_id)
    
    with col5:
        if st.button("🗑️ Delete", key=f"delete_{project_id}"):
            delete_project(project_id)
    
    # Show detailed view if requested
    if st.session_state.get(f"show_project_{project_id}", False):
        with st.container():
            st.markdown("---")
            render_project_details(project)

def render_project_details(project: Dict[str, Any]) -> None:
    """
    Render detailed project information.
    
    Args:
        project: Project data dictionary
    """
    
    st.markdown("**📋 Project Details**")
    
    # Convert to JSON for detailed view
    st.json(project)

def render_projects_as_table(projects: List[Dict[str, Any]]) -> None:
    """
    Render projects as a table.
    
    Args:
        projects: List of project dictionaries
    """
    
    # Prepare table data
    table_data = []
    for project in projects:
        table_data.append({
            'Name': project.get('name', 'Unknown'),
            'Status': project.get('status', 'unknown'),
            'Priority': project.get('priority', 'unknown'),
            'Progress': f"{project.get('progress', 0)}%",
            'Outputs': len(project.get('outputs', [])),
            'Created': format_date(project.get('created_at')),
            'Tags': ', '.join(project.get('tags', [])),
            'Actions': ''  # Will be handled separately
        })
    
    # Display as table
    st.table(table_data)

def get_filtered_projects() -> List[Dict[str, Any]]:
    """
    Get projects filtered based on current filter settings.
    
    Returns:
        List of filtered project dictionaries
    """
    
    try:
        # Get all projects from API
        response = st.session_state.rest_client.get_projects()
        
        if not response['success']:
            st.error(f"Failed to load projects: {response['message']}")
            return []
        
        projects = response['data']
        
        # Apply filters
        filters = st.session_state.get('history_filters', {})
        
        if not filters:
            return projects
        
        filtered_projects = []
        
        for project in projects:
            # Search query filter
            search_query = filters.get('search_query', '').lower()
            if search_query:
                name = project.get('name', '').lower()
                brief = project.get('brief', '').lower()
                if search_query not in name and search_query not in brief:
                    continue
            
            # Status filter
            status_filter = filters.get('status', 'All')
            if status_filter != 'All' and project.get('status') != status_filter:
                continue
            
            # Priority filter
            priority_filter = filters.get('priority', 'All')
            if priority_filter != 'All' and project.get('priority') != priority_filter:
                continue
            
            # Date range filter
            date_range = filters.get('date_range', 'All Time')
            if date_range != 'All Time':
                project_date = datetime.fromisoformat(project.get('created_at', ''))
                now = datetime.now()
                
                if date_range == 'Today' and project_date.date() != now.date():
                    continue
                elif date_range == 'This Week' and (now - project_date).days > 7:
                    continue
                elif date_range == 'This Month' and (now - project_date).days > 30:
                    continue
            
            # Created by filter
            created_by = filters.get('created_by', '').lower()
            if created_by:
                project_creator = project.get('created_by', '').lower()
                if created_by not in project_creator:
                    continue
            
            # Output type filter
            output_type_filter = filters.get('output_type', 'All')
            if output_type_filter != 'All':
                outputs = project.get('outputs', [])
                has_output_type = any(
                    output.get('type') == output_type_filter 
                    for output in outputs
                )
                if not has_output_type:
                    continue
            
            # Minimum progress filter
            min_progress = filters.get('min_progress', 0)
            if project.get('progress', 0) < min_progress:
                continue
            
            # Tags filter
            tags_filter = filters.get('tags', '').lower()
            if tags_filter:
                project_tags = [tag.lower() for tag in project.get('tags', [])]
                if not any(tags_filter in tag for tag in project_tags):
                    continue
            
            filtered_projects.append(project)
        
        # Sort by creation date (newest first)
        filtered_projects.sort(key=lambda x: x.get('created_at', ''), reverse=True)
        
        return filtered_projects
    
    except Exception as e:
        logger.error(f"Error filtering projects: {e}")
        st.error(f"Error loading project history: {str(e)}")
        return []

def edit_project(project_id: str) -> None:
    """Edit a project."""
    st.session_state.edit_project_id = project_id
    st.info(f"Edit functionality for project {project_id} would be implemented here")

def resume_project(project_id: str) -> None:
    """Resume a project."""
    try:
        response = st.session_state.rest_client.resume_project(project_id)
        
        if response['success']:
            st.success(f"✅ Project {project_id} resumed successfully")
            st.rerun()
        else:
            st.error(f"❌ Failed to resume project: {response['message']}")
    
    except Exception as e:
        logger.error(f"Error resuming project {project_id}: {e}")
        st.error(f"❌ Resume failed: {str(e)}")

def duplicate_project(project_id: str) -> None:
    """Duplicate a project."""
    try:
        response = st.session_state.rest_client.duplicate_project(project_id)
        
        if response['success']:
            st.success(f"✅ Project duplicated successfully")
            st.rerun()
        else:
            st.error(f"❌ Failed to duplicate project: {response['message']}")
    
    except Exception as e:
        logger.error(f"Error duplicating project {project_id}: {e}")
        st.error(f"❌ Duplicate failed: {str(e)}")

def delete_project(project_id: str) -> None:
    """Delete a project."""
    
    if not st.session_state.get(f"confirm_delete_project_{project_id}", False):
        if st.button(f"⚠️ Confirm Delete Project", key=f"confirm_delete_project_{project_id}"):
            st.session_state[f"confirm_delete_project_{project_id}"] = True
            st.rerun()
        return
    
    try:
        response = st.session_state.rest_client.delete_project(project_id)
        
        if response['success']:
            st.success("✅ Project deleted successfully")
            st.rerun()
        else:
            st.error(f"❌ Failed to delete project: {response['message']}")
    
    except Exception as e:
        logger.error(f"Error deleting project {project_id}: {e}")
        st.error(f"❌ Delete failed: {str(e)}")
    
    # Clear confirmation state
    st.session_state[f"confirm_delete_project_{project_id}"] = False

def get_status_icon(status: str) -> str:
    """Get status icon for project status."""
    status_icons = {
        'draft': '📝',
        'active': '🔄',
        'completed': '✅',
        'archived': '📚',
        'cancelled': '⏹️'
    }
    return status_icons.get(status.lower(), '❓')

def get_status_color(status: str) -> str:
    """Get status color for project status."""
    status_colors = {
        'draft': '#ffa500',    # Orange
        'active': '#1f77b4',   # Blue
        'completed': '#2ca02c', # Green
        'archived': '#7f7f7f',  # Gray
        'cancelled': '#d62728'  # Red
    }
    return status_colors.get(status.lower(), '#7f7f7f')

def get_priority_color(priority: str) -> str:
    """Get color for priority level."""
    priority_colors = {
        'Low': '#2ca02c',      # Green
        'Normal': '#1f77b4',   # Blue
        'High': '#ff7f0e',     # Orange
        'Critical': '#d62728'  # Red
    }
    return priority_colors.get(priority, '#7f7f7f')

def format_date(date_str: str) -> str:
    """Format date string for display."""
    if not date_str:
        return "Unknown"
    
    try:
        dt = datetime.fromisoformat(date_str)
        return dt.strftime('%Y-%m-%d %H:%M')
    except:
        return "Invalid Date"