"""
Project creation component for new project initialization via text brief.
"""

import streamlit as st
import logging
import uuid
from datetime import datetime
from typing import Dict, Any, Optional

from streamlit_ui.utils.constants import (
    VALIDATION, PRIORITY_LEVELS, UI_ICONS, PROJECT_STATUS
)
from streamlit_ui.utils.config import get_agent_templates

logger = logging.getLogger(__name__)

def render_project_creation():
    """Render the project creation interface."""
    
    st.header(f"{UI_ICONS['project']} Create New Project")
    
    # Create form for project creation
    with st.form("project_creation_form", clear_on_submit=False):
        
        # Basic project information
        col1, col2 = st.columns([2, 1])
        
        with col1:
            project_name = st.text_input(
                "Project Name",
                placeholder="Enter a descriptive name for your project",
                help=f"Name must be between {VALIDATION['MIN_PROJECT_NAME_LENGTH']} and {VALIDATION['MAX_PROJECT_NAME_LENGTH']} characters"
            )
        
        with col2:
            project_priority = st.selectbox(
                "Priority",
                options=PRIORITY_LEVELS,
                index=1,  # Normal
                help="Project priority level"
            )
        
        # Project brief (main description)
        project_brief = st.text_area(
            "Project Brief",
            height=200,
            placeholder="Describe your project in detail. Include:\n- What you want to build\n- Target audience\n- Key features\n- Technical requirements\n- Any constraints or preferences",
            help=f"Brief must be between {VALIDATION['MIN_BRIEF_LENGTH']} and {VALIDATION['MAX_BRIEF_LENGTH']} characters"
        )
        
        # Advanced options
        with st.expander("Advanced Options"):
            
            col1, col2 = st.columns(2)
            
            with col1:
                # Output types selection
                output_types = st.multiselect(
                    "Expected Outputs",
                    options=[
                        "Product Requirements Document (PRD)",
                        "System Architecture Diagram", 
                        "Source Code Bundle",
                        "UI/UX Design Assets",
                        "Technical Documentation",
                        "Test Suite"
                    ],
                    default=["Product Requirements Document (PRD)", "Source Code Bundle"],
                    help="Select the types of outputs you expect from this project"
                )
                
                # Project tags
                project_tags = st.text_input(
                    "Project Tags",
                    placeholder="web, ai, mobile (comma-separated)",
                    help="Optional tags for project categorization"
                )
            
            with col2:
                # Deadline (optional)
                project_deadline = st.date_input(
                    "Target Deadline",
                    value=None,
                    help="Optional target completion date"
                )
                
                # Budget estimate (optional)
                budget_estimate = st.number_input(
                    "Budget Estimate ($)",
                    min_value=0,
                    max_value=1000000,
                    value=0,
                    step=1000,
                    help="Optional budget estimate for the project"
                )
                
                # Team size
                team_size = st.number_input(
                    "Team Size",
                    min_value=1,
                    max_value=100,
                    value=1,
                    help="Expected team size for this project"
                )
        
        # Configuration summary
        with st.expander("Configuration Summary"):
            
            current_config = get_current_sidebar_config()
            
            st.markdown("**LLM Configuration:**")
            if 'llm_config' in current_config:
                llm_config = current_config['llm_config']
                st.json({
                    'Model': f"{llm_config.get('model_name', 'N/A')} ({llm_config.get('provider', 'N/A')})",
                    'Temperature': llm_config.get('temperature', 'N/A'),
                    'Max Tokens': llm_config.get('max_tokens', 'N/A'),
                    'Cost per 1K tokens': f"${llm_config.get('cost_per_1k', 0):.4f}"
                })
            
            st.markdown("**Agent Configuration:**")
            if 'agent_config' in current_config:
                agent_config = current_config['agent_config']
                st.json({
                    'Template': agent_config.get('template', 'N/A'),
                    'Temperature': agent_config.get('temperature', 'N/A'),
                    'Max Iterations': agent_config.get('max_iterations', 'N/A'),
                    'Enabled Tools': agent_config.get('selected_tools', [])
                })
            
            st.markdown("**System Preferences:**")
            if 'system_prefs' in current_config:
                prefs = current_config['system_prefs']
                st.json({
                    'Default Priority': prefs.get('default_priority', 'N/A'),
                    'Update Frequency': f"{prefs.get('update_frequency', 'N/A')}s",
                    'Notifications': prefs.get('notifications', 'N/A')
                })
        
        # Submit button
        col1, col2, col3 = st.columns([1, 2, 1])
        
        with col2:
            submitted = st.form_submit_button(
                f"{UI_ICONS['project']} Create Project",
                use_container_width=True
            )
    
    # Handle form submission
    if submitted:
        try:
            create_project(
                name=project_name,
                brief=project_brief,
                priority=project_priority,
                output_types=output_types if 'output_types' in locals() else [],
                tags=project_tags if 'project_tags' in locals() else "",
                deadline=project_deadline if 'project_deadline' in locals() else None,
                budget=budget_estimate if 'budget_estimate' in locals() else 0,
                team_size=team_size if 'team_size' in locals() else 1
            )
        except Exception as e:
            st.error(f"❌ Project creation failed: {str(e)}")
            logger.error(f"Project creation error: {e}")

def validate_project_input(name: str, brief: str) -> Dict[str, Any]:
    """
    Validate project input data.
    
    Args:
        name: Project name
        brief: Project brief description
        
    Returns:
        Validation result with 'valid', 'errors', and 'warnings' keys
    """
    errors = []
    warnings = []
    
    # Validate project name
    if not name or len(name.strip()) < VALIDATION['MIN_PROJECT_NAME_LENGTH']:
        errors.append(f"Project name must be at least {VALIDATION['MIN_PROJECT_NAME_LENGTH']} characters long")
    elif len(name) > VALIDATION['MAX_PROJECT_NAME_LENGTH']:
        errors.append(f"Project name must be less than {VALIDATION['MAX_PROJECT_NAME_LENGTH']} characters")
    
    # Validate brief
    if not brief or len(brief.strip()) < VALIDATION['MIN_BRIEF_LENGTH']:
        errors.append(f"Project brief must be at least {VALIDATION['MIN_BRIEF_LENGTH']} characters long")
    elif len(brief) > VALIDATION['MAX_BRIEF_LENGTH']:
        errors.append(f"Project brief must be less than {VALIDATION['MAX_BRIEF_LENGTH']} characters")
    
    # Additional business logic warnings
    if brief:
        brief_lower = brief.lower()
        
        # Check for potential issues
        if 'urgent' in brief_lower or 'asap' in brief_lower:
            warnings.append("Project appears urgent - ensure adequate resources are allocated")
        
        if 'cheap' in brief_lower or 'free' in brief_lower or 'budget' in brief_lower:
            warnings.append("Budget constraints mentioned - consider cost optimization")
        
        if len(brief.split('\n')) < 3:
            warnings.append("Consider providing more detailed requirements in the brief")
    
    return {
        'valid': len(errors) == 0,
        'errors': errors,
        'warnings': warnings
    }

def create_project(name: str, brief: str, priority: str, output_types: list, 
                  tags: str, deadline: Optional[datetime.date], budget: int, team_size: int) -> None:
    """
    Create a new project.
    
    Args:
        name: Project name
        brief: Project description
        priority: Priority level
        output_types: Expected output types
        tags: Project tags
        deadline: Optional deadline
        budget: Budget estimate
        team_size: Team size
    """
    
    # Validate input
    validation = validate_project_input(name, brief)
    
    if not validation['valid']:
        for error in validation['errors']:
            st.error(f"❌ {error}")
        return
    
    # Show warnings
    for warning in validation.get('warnings', []):
        st.warning(f"⚠️ {warning}")
    
    # Get current configuration
    config = get_current_sidebar_config()
    
    # Prepare project data
    project_data = {
        'id': str(uuid.uuid4()),
        'name': name.strip(),
        'brief': brief.strip(),
        'priority': priority,
        'status': PROJECT_STATUS['DRAFT'],
        'created_at': datetime.now().isoformat(),
        'created_by': st.session_state.user_info.get('username', 'anonymous'),
        'output_types': output_types,
        'tags': [tag.strip() for tag in tags.split(',') if tag.strip()],
        'deadline': deadline.isoformat() if deadline else None,
        'budget_estimate': budget,
        'team_size': team_size,
        'config': config,
        'progress': 0,
        'jobs': [],
        'outputs': []
    }
    
    # Show creating project state
    with st.spinner(f"🚀 Creating project '{name}'..."):
        try:
            # Send request to backend
            response = st.session_state.rest_client.create_project(project_data)
            
            if response['success']:
                st.success(f"✅ Project '{name}' created successfully!")
                
                # Update session state
                if 'projects' not in st.session_state:
                    st.session_state.projects = []
                
                st.session_state.projects.append(response['data'])
                st.session_state.performance_stats['projects_created'] += 1
                st.session_state.metrics_service.record_project_created()
                
                # Show project details
                with st.expander("Project Details"):
                    st.json(response['data'])
                
                # Option to immediately start the project
                if st.button("▶️ Start Project Now"):
                    start_project(response['data']['id'])
                
                # Clear form for next project
                if st.button("➕ Create Another Project"):
                    st.rerun()
            
            else:
                st.error(f"❌ Failed to create project: {response['message']}")
        
        except Exception as e:
            logger.error(f"Error creating project: {e}")
            st.error(f"❌ Project creation failed: {str(e)}")

def start_project(project_id: str) -> None:
    """
    Start processing a project.
    
    Args:
        project_id: ID of the project to start
    """
    
    with st.spinner("Starting project..."):
        try:
            # Send start request to backend
            response = st.session_state.rest_client.start_project(project_id)
            
            if response['success']:
                st.success("🚀 Project started successfully!")
                
                # Update project status in session state
                for project in st.session_state.projects:
                    if project['id'] == project_id:
                        project['status'] = PROJECT_STATUS['ACTIVE']
                        project['started_at'] = datetime.now().isoformat()
                        break
                
                st.rerun()
            
            else:
                st.error(f"❌ Failed to start project: {response['message']}")
        
        except Exception as e:
            logger.error(f"Error starting project: {e}")
            st.error(f"❌ Project start failed: {str(e)}")

def get_current_sidebar_config() -> Dict[str, Any]:
    """
    Get the current configuration from sidebar settings.
    
    Returns:
        Dictionary containing current configuration
    """
    return {
        'llm_config': st.session_state.get('llm_config', {}),
        'agent_config': st.session_state.get('agent_config', {}),
        'system_prefs': st.session_state.get('system_prefs', {}),
        'quick_template': st.session_state.get('quick_template', None)
    }

def render_quick_templates() -> None:
    """Render quick start templates for common project types."""
    
    st.subheader(f"{UI_ICONS['info']} Quick Start Templates")
    
    templates = {
        "🌐 Web Application": {
            "description": "Modern web application with frontend and backend",
            "brief": "Create a modern web application with user authentication, database integration, and responsive design. Include features for user management, data visualization, and real-time updates.",
            "outputs": ["Product Requirements Document (PRD)", "System Architecture Diagram", "Source Code Bundle", "Technical Documentation"],
            "tags": "web, frontend, backend, full-stack"
        },
        "📱 Mobile App": {
            "description": "Cross-platform mobile application",
            "brief": "Build a cross-platform mobile application using React Native. Include user authentication, push notifications, offline capability, and integration with device features like camera and GPS.",
            "outputs": ["Product Requirements Document (PRD)", "Source Code Bundle", "UI/UX Design Assets", "Technical Documentation"],
            "tags": "mobile, react-native, ios, android"
        },
        "🤖 AI/ML Project": {
            "description": "Machine learning project with data pipeline",
            "brief": "Develop a machine learning project including data collection, preprocessing, model training, evaluation, and deployment. Include data visualization and model monitoring capabilities.",
            "outputs": ["Product Requirements Document (PRD)", "Source Code Bundle", "Technical Documentation", "Test Suite"],
            "tags": "machine-learning, ai, data-science, python"
        },
        "🔗 API Service": {
            "description": "RESTful API service with documentation",
            "brief": "Create a RESTful API service with authentication, rate limiting, comprehensive documentation, and automated testing. Include API versioning and monitoring capabilities.",
            "outputs": ["Product Requirements Document (PRD)", "Source Code Bundle", "Technical Documentation", "Test Suite"],
            "tags": "api, rest, backend, microservices"
        },
        "🛒 E-commerce": {
            "description": "Full e-commerce platform",
            "brief": "Build a complete e-commerce platform with product catalog, shopping cart, payment integration, order management, inventory tracking, and admin dashboard.",
            "outputs": ["Product Requirements Document (PRD)", "Source Code Bundle", "UI/UX Design Assets", "Technical Documentation"],
            "tags": "ecommerce, payments, marketplace, full-stack"
        }
    }
    
    # Create tabs for templates
    tab_names = list(templates.keys())
    tabs = st.tabs(tab_names)
    
    for i, (template_name, template_data) in enumerate(templates.items()):
        with tabs[i]:
            st.write(template_data['description'])
            
            # Show template brief
            with st.expander("View Template Brief"):
                st.write(template_data['brief'])
            
            # Show expected outputs
            st.markdown("**Expected Outputs:**")
            for output in template_data['outputs']:
                st.write(f"• {output}")
            
            # Use template button
            if st.button(f"Use {template_name} Template", key=f"template_{i}"):
                st.session_state.quick_template_data = template_data
                st.success(f"✅ {template_name} template loaded!")
                st.rerun()

def use_quick_template() -> None:
    """Use a quick template to pre-fill the project creation form."""
    
    if 'quick_template_data' in st.session_state:
        template_data = st.session_state.quick_template_data
        
        # Pre-fill form with template data
        st.info(f"📋 Using quick template: {template_data['description']}")
        
        # Set template brief in session state for the form to use
        st.session_state.template_brief = template_data['brief']
        st.session_state.template_outputs = template_data['outputs']
        st.session_state.template_tags = template_data['tags']
        
        # Clear template data
        del st.session_state.quick_template_data

def get_template_brief() -> str:
    """Get the current template brief if available."""
    return st.session_state.get('template_brief', '')

def get_template_outputs() -> list:
    """Get the current template outputs if available."""
    return st.session_state.get('template_outputs', [])

def get_template_tags() -> str:
    """Get the current template tags if available."""
    return st.session_state.get('template_tags', '')