"""
Output review component for browsing and managing generated project outputs.
"""

import streamlit as st
import logging
from datetime import datetime
from typing import Dict, Any, List, Optional
import json

from streamlit_ui.utils.constants import UI_ICONS, OUTPUT_TYPES, FILE_TYPES

logger = logging.getLogger(__name__)

def render_output_review():
    """Render the output review interface."""
    
    st.header(f"{UI_ICONS['info']} Output Review")
    
    # Output controls
    col1, col2, col3, col4 = st.columns([1, 1, 1, 2])
    
    with col1:
        if st.button("🔄 Refresh", help="Refresh outputs list"):
            st.rerun()
    
    with col2:
        if st.button("📥 Download All", help="Download all outputs as zip"):
            download_all_outputs()
    
    with col3:
        if st.button("🗑️ Cleanup", help="Clean up old outputs"):
            cleanup_old_outputs()
    
    with col4:
        output_filter = st.selectbox(
            "Filter Outputs",
            options=["All", "Latest", "Failed", "By Type"],
            index=0,
            help="Filter outputs by status or type"
        )
    
    # Get projects with outputs
    projects_with_outputs = get_projects_with_outputs()
    
    if not projects_with_outputs:
        st.info(f"{UI_ICONS['info']} No outputs found. Create and run a project to see outputs here.")
        return
    
    # Filter projects based on selection
    if output_filter == "Latest":
        projects_with_outputs = projects_with_outputs[:10]  # Latest 10
    elif output_filter == "Failed":
        projects_with_outputs = [p for p in projects_with_outputs if p.get('has_failed_outputs', False)]
    
    # Display projects with outputs
    st.subheader(f"Projects with Outputs ({len(projects_with_outputs)})")
    
    # Output type tabs
    if output_filter == "By Type":
        render_outputs_by_type(projects_with_outputs)
    else:
        render_projects_outputs(projects_with_outputs)

def render_projects_outputs(projects: List[Dict[str, Any]]) -> None:
    """
    Render outputs grouped by project.
    
    Args:
        projects: List of projects with outputs
    """
    
    for project in projects:
        render_project_output_card(project)

def render_project_output_card(project: Dict[str, Any]) -> None:
    """
    Render a project output card.
    
    Args:
        project: Project data with outputs
    """
    
    project_id = project.get('id', 'unknown')
    project_name = project.get('name', 'Unknown Project')
    project_status = project.get('status', 'unknown')
    outputs = project.get('outputs', [])
    
    # Project card
    with st.expander(f"{get_status_icon(project_status)} {project_name}", expanded=False):
        
        # Project info
        col1, col2 = st.columns([2, 1])
        
        with col1:
            st.markdown(f"**Project ID:** {project_id}")
            st.markdown(f"**Status:** {project_status}")
            if project.get('created_at'):
                created_time = datetime.fromisoformat(project['created_at'])
                st.markdown(f"**Created:** {created_time.strftime('%Y-%m-%d %H:%M:%S')}")
        
        with col2:
            # Output summary
            total_outputs = len(outputs)
            successful_outputs = len([o for o in outputs if o.get('status') == 'completed'])
            failed_outputs = len([o for o in outputs if o.get('status') == 'failed'])
            
            st.metric("Total Outputs", total_outputs)
            st.metric("Successful", successful_outputs)
            st.metric("Failed", failed_outputs)
        
        # Render outputs
        if outputs:
            st.markdown("---")
            st.markdown("**Generated Outputs:**")
            
            # Group outputs by type
            outputs_by_type = {}
            for output in outputs:
                output_type = output.get('type', 'Unknown')
                if output_type not in outputs_by_type:
                    outputs_by_type[output_type] = []
                outputs_by_type[output_type].append(output)
            
            # Render each output type
            for output_type, type_outputs in outputs_by_type.items():
                render_output_type_section(output_type, type_outputs)
        else:
            st.info("No outputs generated yet")

def render_output_type_section(output_type: str, outputs: List[Dict[str, Any]]) -> None:
    """
    Render a section for a specific output type.
    
    Args:
        output_type: Type of outputs
        outputs: List of outputs of this type
    """
    
    st.markdown(f"### {OUTPUT_TYPES.get(output_type, output_type)}")
    
    for i, output in enumerate(outputs):
        render_individual_output(output, f"{output_type}_{i}")

def render_individual_output(output: Dict[str, Any], output_key: str) -> None:
    """
    Render an individual output.
    
    Args:
        output: Output data dictionary
        output_key: Unique key for this output
    """
    
    output_id = output.get('id', 'unknown')
    output_name = output.get('name', f'Output {output_id[:8]}')
    output_status = output.get('status', 'unknown')
    output_size = output.get('size_bytes', 0)
    output_created = output.get('created_at', '')
    
    # Output status
    col1, col2, col3 = st.columns([3, 1, 1])
    
    with col1:
        status_icon = get_status_icon(output_status)
        st.markdown(f"**{status_icon} {output_name}**")
        
        if output_created:
            created_time = datetime.fromisoformat(output_created)
            st.caption(f"Created: {created_time.strftime('%Y-%m-%d %H:%M:%S')} | "
                      f"Size: {format_file_size(output_size)}")
    
    with col2:
        status_color = get_status_color(output_status)
        st.markdown(
            f'<span style="background-color: {status_color}; color: white; padding: 2px 8px; '
            f'border-radius: 12px; font-size: 0.8em;">{output_status.upper()}</span>',
            unsafe_allow_html=True
        )
    
    with col3:
        # Output actions
        render_output_actions(output)
    
    # Output content preview or download
    render_output_content(output, output_key)

def render_output_actions(output: Dict[str, Any]) -> None:
    """
    Render actions for an output.
    
    Args:
        output: Output data dictionary
    """
    
    output_id = output.get('id')
    output_status = output.get('status', 'unknown')
    
    col1, col2, col3 = st.columns(3)
    
    with col1:
        if output_status == 'completed':
            if st.button("👁️", key=f"view_{output_id}", help="Preview output"):
                st.session_state[f"show_preview_{output_id}"] = not st.session_state.get(f"show_preview_{output_id}", False)
    
    with col2:
        if output_status == 'completed':
            if st.button("📥", key=f"download_{output_id}", help="Download output"):
                download_output(output_id)
    
    with col3:
        if st.button("🗑️", key=f"delete_{output_id}", help="Delete output"):
            delete_output(output_id)

def render_output_content(output: Dict[str, Any], output_key: str) -> None:
    """
    Render the content of an output.
    
    Args:
        output: Output data dictionary
        output_key: Key for this output
    """
    
    output_id = output.get('id')
    output_type = output.get('type', 'unknown')
    output_status = output.get('status', 'unknown')
    
    if output_status != 'completed':
        return
    
    # Preview section
    if st.session_state.get(f"show_preview_{output_id}", False):
        with st.container():
            st.markdown("---")
            st.markdown("**Preview:**")
            
            # Handle different output types
            if output_type == 'PRD':
                render_prd_preview(output)
            elif output_type == 'ARCHITECTURE':
                render_architecture_preview(output)
            elif output_type == 'CODE_BUNDLE':
                render_code_bundle_preview(output)
            elif output_type == 'DESIGN_ASSETS':
                render_design_assets_preview(output)
            else:
                render_generic_output_preview(output)

def render_prd_preview(output: Dict[str, Any]) -> None:
    """Render Product Requirements Document preview."""
    
    content = output.get('content', '')
    if content:
        # Show first 1000 characters
        preview_text = content[:1000] + "..." if len(content) > 1000 else content
        
        st.text_area(
            "PRD Content (Preview)",
            value=preview_text,
            height=300,
            disabled=True
        )
        
        if len(content) > 1000:
            st.info(f"Showing first 1000 characters. Total length: {len(content)} characters.")

def render_architecture_preview(output: Dict[str, Any]) -> None:
    """Render architecture diagram preview."""
    
    diagram_url = output.get('diagram_url', '')
    diagram_description = output.get('description', '')
    
    if diagram_url:
        try:
            st.image(diagram_url, caption="Architecture Diagram", use_column_width=True)
        except Exception as e:
            st.error(f"Could not load diagram: {str(e)}")
    
    if diagram_description:
        st.markdown("**Description:**")
        st.write(diagram_description)

def render_code_bundle_preview(output: Dict[str, Any]) -> None:
    """Render code bundle preview."""
    
    files = output.get('files', [])
    
    if files:
        # Select file to preview
        file_names = [f.get('name', f'File {i}') for i, f in enumerate(files)]
        selected_file = st.selectbox(
            "Select file to preview",
            options=file_names,
            key=f"file_selector_{output.get('id', 'unknown')}"
        )
        
        # Show selected file content
        selected_file_data = None
        for file_data in files:
            if file_data.get('name') == selected_file:
                selected_file_data = file_data
                break
        
        if selected_file_data:
            file_content = selected_file_data.get('content', '')
            file_language = get_file_language(selected_file_data.get('name', ''))
            
            if file_content:
                st.code(file_content, language=file_language)
            else:
                st.info("File content not available for preview")
        
        # Show file structure
        with st.expander("File Structure"):
            for file_data in files:
                file_name = file_data.get('name', 'Unknown')
                file_size = file_data.get('size_bytes', 0)
                st.text(f"📄 {file_name} ({format_file_size(file_size)})")
    
    else:
        st.info("No files in this code bundle")

def render_design_assets_preview(output: Dict[str, Any]) -> None:
    """Render design assets preview."""
    
    assets = output.get('assets', [])
    
    if assets:
        # Create columns for asset previews
        cols_per_row = 3
        num_rows = (len(assets) + cols_per_row - 1) // cols_per_row
        
        for row in range(num_rows):
            cols = st.columns(cols_per_row)
            
            for col_idx in range(cols_per_row):
                asset_idx = row * cols_per_row + col_idx
                if asset_idx < len(assets):
                    asset = assets[asset_idx]
                    asset_url = asset.get('url', '')
                    asset_name = asset.get('name', f'Asset {asset_idx}')
                    asset_type = asset.get('type', 'image')
                    
                    with cols[col_idx]:
                        if asset_type in ['image', 'png', 'jpg', 'jpeg']:
                            try:
                                st.image(asset_url, caption=asset_name, use_column_width=True)
                            except Exception as e:
                                st.error(f"Could not load image: {str(e)}")
                        else:
                            st.info(f"Preview not available for {asset_type}")
                        
                        # Asset info
                        st.caption(f"Type: {asset_type}")
                        if asset.get('description'):
                            st.caption(asset['description'])

def render_generic_output_preview(output: Dict[str, Any]) -> None:
    """Render preview for generic output types."""
    
    content = output.get('content', '')
    if content:
        st.text_area(
            "Content Preview",
            value=content[:2000] + "..." if len(content) > 2000 else content,
            height=200,
            disabled=True
        )

def render_outputs_by_type(projects: List[Dict[str, Any]]) -> None:
    """
    Render outputs grouped by output type.
    
    Args:
        projects: List of projects with outputs
    """
    
    # Collect all outputs by type
    outputs_by_type = {}
    
    for project in projects:
        for output in project.get('outputs', []):
            output_type = output.get('type', 'Unknown')
            if output_type not in outputs_by_type:
                outputs_by_type[output_type] = []
            outputs_by_type[output_type].append({
                **output,
                'project_name': project.get('name', 'Unknown Project')
            })
    
    # Create tabs for each output type
    if outputs_by_type:
        tab_names = [OUTPUT_TYPES.get(output_type, output_type) for output_type in outputs_by_type.keys()]
        tabs = st.tabs(tab_names)
        
        for i, (output_type, outputs) in enumerate(outputs_by_type.items()):
            with tabs[i]:
                st.markdown(f"**Total {OUTPUT_TYPES.get(output_type, output_type)}: {len(outputs)}**")
                
                # Show each output
                for output in outputs:
                    project_name = output.get('project_name', 'Unknown Project')
                    
                    with st.container():
                        col1, col2, col3 = st.columns([2, 1, 1])
                        
                        with col1:
                            st.markdown(f"**{project_name}**")
                            st.caption(f"Created: {datetime.fromisoformat(output.get('created_at', '')).strftime('%Y-%m-%d %H:%M:%S')}")
                        
                        with col2:
                            status_color = get_status_color(output.get('status', 'unknown'))
                            st.markdown(
                                f'<span style="background-color: {status_color}; color: white; padding: 2px 8px; '
                                f'border-radius: 12px; font-size: 0.8em;">{output.get("status", "unknown").upper()}</span>',
                                unsafe_allow_html=True
                            )
                        
                        with col3:
                            if output.get('status') == 'completed':
                                if st.button("📥 Download", key=f"download_type_{output.get('id', 'unknown')}"):
                                    download_output(output['id'])
                        
                        st.markdown("---")

def get_projects_with_outputs() -> List[Dict[str, Any]]:
    """
    Get list of projects that have generated outputs.
    
    Returns:
        List of projects with outputs
    """
    
    try:
        # Get all projects
        response = st.session_state.rest_client.get_projects()
        
        if response['success']:
            projects = response['data']
            
            # Filter projects that have outputs
            projects_with_outputs = []
            for project in projects:
                if project.get('outputs') and len(project['outputs']) > 0:
                    # Check if any outputs are completed
                    has_completed_outputs = any(
                        output.get('status') == 'completed' 
                        for output in project['outputs']
                    )
                    
                    if has_completed_outputs:
                        # Mark if project has failed outputs
                        project['has_failed_outputs'] = any(
                            output.get('status') == 'failed' 
                            for output in project['outputs']
                        )
                        projects_with_outputs.append(project)
            
            # Sort by creation date (newest first)
            projects_with_outputs.sort(
                key=lambda x: x.get('created_at', ''), 
                reverse=True
            )
            
            return projects_with_outputs
        
    except Exception as e:
        logger.error(f"Error fetching projects with outputs: {e}")
    
    return []

def download_output(output_id: str) -> None:
    """
    Download a specific output.
    
    Args:
        output_id: ID of the output to download
    """
    
    try:
        response = st.session_state.rest_client.download_output(output_id)
        
        if response['success']:
            output_data = response['data']
            file_content = output_data.get('content', b'')
            file_name = output_data.get('filename', f'output_{output_id}')
            content_type = output_data.get('content_type', 'application/octet-stream')
            
            st.download_button(
                label=f"📥 Download {file_name}",
                data=file_content,
                file_name=file_name,
                mime=content_type
            )
            
            st.success(f"✅ Download prepared for {file_name}")
        else:
            st.error(f"❌ Failed to download output: {response['message']}")
    
    except Exception as e:
        logger.error(f"Error downloading output {output_id}: {e}")
        st.error(f"❌ Download failed: {str(e)}")

def download_all_outputs() -> None:
    """Download all outputs as a zip file."""
    
    projects_with_outputs = get_projects_with_outputs()
    
    if not projects_with_outputs:
        st.info("No outputs available for download")
        return
    
    try:
        response = st.session_state.rest_client.download_all_outputs()
        
        if response['success']:
            zip_data = response['data']['zip_content']
            zip_filename = response['data']['filename']
            
            st.download_button(
                label="📥 Download All Outputs as ZIP",
                data=zip_data,
                file_name=zip_filename,
                mime="application/zip"
            )
            
            st.success("✅ All outputs prepared for download")
        else:
            st.error(f"❌ Failed to prepare downloads: {response['message']}")
    
    except Exception as e:
        logger.error(f"Error preparing all downloads: {e}")
        st.error(f"❌ Download preparation failed: {str(e)}")

def delete_output(output_id: str) -> None:
    """
    Delete a specific output.
    
    Args:
        output_id: ID of the output to delete
    """
    
    if not st.session_state.get(f"confirm_delete_{output_id}", False):
        if st.button(f"⚠️ Confirm Delete", key=f"confirm_delete_{output_id}"):
            st.session_state[f"confirm_delete_{output_id}"] = True
            st.rerun()
        return
    
    try:
        response = st.session_state.rest_client.delete_output(output_id)
        
        if response['success']:
            st.success("✅ Output deleted successfully")
            st.rerun()
        else:
            st.error(f"❌ Failed to delete output: {response['message']}")
    
    except Exception as e:
        logger.error(f"Error deleting output {output_id}: {e}")
        st.error(f"❌ Delete failed: {str(e)}")
    
    # Clear confirmation state
    st.session_state[f"confirm_delete_{output_id}"] = False

def cleanup_old_outputs() -> None:
    """Clean up old outputs based on retention policy."""
    
    st.info("🧹 Starting cleanup of old outputs...")
    
    try:
        response = st.session_state.rest_client.cleanup_old_outputs(days=30)
        
        if response['success']:
            cleaned_count = response['data'].get('cleaned_count', 0)
            freed_space = response['data'].get('freed_space_bytes', 0)
            
            st.success(f"🧹 Cleaned up {cleaned_count} old outputs, freed {format_file_size(freed_space)}")
        else:
            st.warning(f"⚠️ Cleanup completed with warnings: {response['message']}")
    
    except Exception as e:
        logger.error(f"Error during cleanup: {e}")
        st.error(f"❌ Cleanup failed: {str(e)}")

def get_status_icon(status: str) -> str:
    """Get status icon for output status."""
    status_icons = {
        'pending': '⏳',
        'processing': '🔄',
        'completed': '✅',
        'failed': '❌'
    }
    return status_icons.get(status.lower(), '❓')

def get_status_color(status: str) -> str:
    """Get status color for output status."""
    status_colors = {
        'pending': '#ffa500',  # Orange
        'processing': '#1f77b4',  # Blue
        'completed': '#2ca02c',  # Green
        'failed': '#d62728'     # Red
    }
    return status_colors.get(status.lower(), '#7f7f7f')

def format_file_size(size_bytes: int) -> str:
    """Format file size in human readable format."""
    if size_bytes == 0:
        return "0 B"
    
    size_names = ["B", "KB", "MB", "GB", "TB"]
    i = 0
    size = float(size_bytes)
    
    while size >= 1024.0 and i < len(size_names) - 1:
        size /= 1024.0
        i += 1
    
    return f"{size:.1f} {size_names[i]}"

def get_file_language(filename: str) -> str:
    """Get language for code highlighting based on file extension."""
    
    extensions = {
        '.py': 'python',
        '.js': 'javascript',
        '.html': 'html',
        '.css': 'css',
        '.json': 'json',
        '.yaml': 'yaml',
        '.yml': 'yaml',
        '.xml': 'xml',
        '.txt': 'text',
        '.md': 'markdown'
    }
    
    import os
    ext = os.path.splitext(filename)[1].lower()
    return extensions.get(ext, 'text')