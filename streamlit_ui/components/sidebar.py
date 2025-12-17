"""
Sidebar component for system settings and navigation.
"""

import streamlit as st
import logging
import time
from typing import Dict, Any, List

from streamlit_ui.utils.config import get_llm_models, get_agent_templates
from streamlit_ui.utils.constants import (
    PRIORITY_LEVELS, UI_ICONS, JOB_STATUS, PROJECT_STATUS
)

logger = logging.getLogger(__name__)

def render_sidebar():
    """Render the sidebar with system settings and navigation options."""
    
    with st.sidebar:
        # App branding
        st.markdown("""
        <div style="text-align: center; padding: 1rem 0;">
            <h3>🚀 ProjectGen AI</h3>
            <p style="font-size: 0.8em; color: #666;">System Settings</p>
        </div>
        """, unsafe_allow_html=True)
        
        st.divider()
        
        # LLM Model Configuration
        st.subheader(f"{UI_ICONS['settings']} LLM Configuration")
        
        llm_models = get_llm_models()
        model_options = {model['name']: model for model in llm_models}
        
        selected_model_name = st.selectbox(
            "LLM Model",
            options=list(model_options.keys()),
            index=0,
            help="Select the LLM model for project generation"
        )
        
        selected_model = model_options[selected_model_name]
        
        # Model-specific parameters
        col1, col2 = st.columns(2)
        
        with col1:
            model_temperature = st.slider(
                "Temperature",
                min_value=0.0,
                max_value=1.0,
                value=0.7,
                step=0.1,
                help="Controls creativity vs consistency"
            )
        
        with col2:
            model_max_tokens = st.slider(
                "Max Tokens",
                min_value=512,
                max_value=8192,
                value=selected_model.get('max_tokens', 4096),
                step=256,
                help="Maximum response length"
            )
        
        # Update model configuration in session state
        if 'llm_config' not in st.session_state:
            st.session_state.llm_config = {}
        
        st.session_state.llm_config.update({
            'model_id': selected_model['id'],
            'model_name': selected_model['name'],
            'provider': selected_model['provider'],
            'temperature': model_temperature,
            'max_tokens': model_max_tokens,
            'cost_per_1k': selected_model.get('cost_per_1k', 0.0)
        })
        
        st.divider()
        
        # Agent Configuration
        st.subheader(f"{UI_ICONS['info']} Agent Settings")
        
        agent_templates = get_agent_templates()
        agent_options = {template['name']: template for template in agent_templates.values()}
        
        selected_agent_name = st.selectbox(
            "Agent Template",
            options=list(agent_options.keys()),
            index=0,
            help="Select the agent template for project generation"
        )
        
        selected_agent = agent_options[selected_agent_name]
        
        # Agent-specific parameters
        agent_temperature = st.slider(
            "Agent Temperature",
            min_value=0.0,
            max_value=1.0,
            value=selected_agent.get('temperature', 0.7),
            step=0.1,
            help="Agent creativity level"
        )
        
        agent_max_iterations = st.slider(
            "Max Iterations",
            min_value=1,
            max_value=50,
            value=selected_agent.get('max_iterations', 10),
            step=1,
            help="Maximum agent iterations per task"
        )
        
        # Tools selection
        available_tools = selected_agent.get('tools', [])
        if available_tools:
            selected_tools = st.multiselect(
                "Enabled Tools",
                options=available_tools,
                default=available_tools,
                help="Select tools for this agent"
            )
        
        # Update agent configuration
        if 'agent_config' not in st.session_state:
            st.session_state.agent_config = {}
        
        st.session_state.agent_config.update({
            'template': selected_agent_name,
            'temperature': agent_temperature,
            'max_iterations': agent_max_iterations,
            'selected_tools': selected_tools if 'selected_tools' in locals() else available_tools,
            'system_prompt': selected_agent.get('system_prompt', '')
        })
        
        st.divider()
        
        # System Preferences
        st.subheader(f"{UI_ICONS['info']} System Preferences")
        
        # Default priority level
        default_priority = st.selectbox(
            "Default Priority",
            options=PRIORITY_LEVELS,
            index=1,  # "Normal"
            help="Default priority level for new projects"
        )
        
        # Real-time update settings
        update_frequency = st.slider(
            "Update Frequency (seconds)",
            min_value=1,
            max_value=30,
            value=5,
            help="How often to poll for updates when WebSocket is unavailable"
        )
        
        # Notifications
        enable_notifications = st.checkbox(
            "Enable Notifications",
            value=True,
            help="Show system notifications and alerts"
        )
        
        # Save preferences
        if 'system_prefs' not in st.session_state:
            st.session_state.system_prefs = {}
        
        st.session_state.system_prefs.update({
            'default_priority': default_priority,
            'update_frequency': update_frequency,
            'notifications': enable_notifications,
            'llm_cost_tracking': True,
            'auto_save': True
        })
        
        st.divider()
        
        # Project Templates
        st.subheader(f"{UI_ICONS['project']} Project Templates")
        
        templates = {
            "Web Application": "Modern web application with React frontend and Python backend",
            "Mobile App": "Cross-platform mobile application using React Native",
            "API Service": "RESTful API service with authentication and documentation",
            "Data Pipeline": "Data processing pipeline with ETL and analytics",
            "Machine Learning": "ML model with training, evaluation, and deployment",
            "DevOps Setup": "CI/CD pipeline with containerization and monitoring",
            "E-commerce": "Full e-commerce platform with payment integration",
            "Content Management": "CMS with user management and content editor"
        }
        
        selected_template = st.selectbox(
            "Quick Start Template",
            options=list(templates.keys()),
            help="Pre-configured project template for quick setup"
        )
        
        if selected_template:
            st.session_state.quick_template = {
                'name': selected_template,
                'description': templates[selected_template],
                'llm_config': st.session_state.llm_config.copy(),
                'agent_config': st.session_state.agent_config.copy()
            }
        
        st.divider()
        
        # Performance Monitoring
        st.subheader(f"{UI_ICONS['monitor']} Performance")
        
        # Initialize performance stats if not exists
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
        
        # Get cache performance if available
        cache_hit_rate = "N/A"
        if hasattr(st.session_state, 'cache_service'):
            cache_stats = st.session_state.cache_service.get_stats()
            cache_hit_rate = cache_stats['hit_rate']
        
        # Display enhanced performance stats
        col1, col2 = st.columns(2)
        with col1:
            st.metric("Projects", st.session_state.performance_stats['projects_created'])
            st.metric("Cache Hit Rate", cache_hit_rate)
        with col2:
            st.metric("API Calls", st.session_state.performance_stats['api_calls_today'])
            st.metric("Memory", f"{st.session_state.performance_stats['memory_usage_mb']:.1f}MB")
        
        col3, col4 = st.columns(2)
        with col3:
            st.metric("Errors", st.session_state.performance_stats['errors_encountered'])
        with col4:
            st.metric("Avg Time", f"{st.session_state.performance_stats['avg_response_time']:.2f}s")
        
        # Performance status indicators
        if st.session_state.performance_stats['errors_encountered'] > 10:
            st.warning("⚠️ High error count detected")
        
        if hasattr(st.session_state, 'cache_service'):
            cache_stats = st.session_state.cache_service.get_stats()
            hit_rate = float(cache_stats['hit_rate'].replace('%', ''))
            if hit_rate < 50:
                st.warning("⚠️ Low cache hit rate")
        
        # Quick performance actions
        if st.button("🧹 Quick Cleanup", help="Clear old data and optimize memory"):
            if hasattr(st.session_state, 'websocket_client'):
                st.session_state.websocket_client.cleanup_memory()
            if hasattr(st.session_state, 'cache_service'):
                st.session_state.cache_service.clear()
            st.success("✅ Cleanup completed!")
            time.sleep(1)
            st.rerun()
        
        st.divider()
        
        # Quick Actions
        st.subheader(f"{UI_ICONS['info']} Quick Actions")
        
        if st.button("🔄 Refresh Config", use_container_width=True):
            st.rerun()
        
        if st.button("💾 Save Settings", use_container_width=True):
            try:
                # In a real app, this would save to backend
                st.success("✅ Settings saved successfully!")
                st.session_state.performance_stats['api_calls_today'] += 1
            except Exception as e:
                st.error(f"❌ Failed to save settings: {str(e)}")
        
        if st.button("🔄 Reset to Defaults", use_container_width=True):
            # Reset session state
            for key in ['llm_config', 'agent_config', 'system_prefs']:
                if key in st.session_state:
                    del st.session_state[key]
            
            st.rerun()
        
        st.divider()
        
        # System Information
        st.subheader(f"{UI_ICONS['info']} System Info")
        
        with st.expander("Configuration Details"):
            st.json({
                'LLM Model': st.session_state.llm_config.get('model_name', 'Not selected'),
                'Agent': st.session_state.agent_config.get('template', 'Not selected'),
                'Priority': st.session_state.system_prefs.get('default_priority', 'Normal'),
                'Update Frequency': f"{st.session_state.system_prefs.get('update_frequency', 5)}s",
                'Notifications': st.session_state.system_prefs.get('notifications', True)
            })
        
        with st.expander("Session Details"):
            session_info = {
                'Session ID': st.session_state.get('session_id', 'Unknown'),
                'User': st.session_state.user_info.get('username', 'Anonymous') if st.session_state.user_info else 'Not logged in',
                'Login Time': st.session_state.user_info.get('login_time', 'N/A') if st.session_state.user_info else 'N/A',
                'Projects Created': st.session_state.performance_stats['projects_created'],
                'WebSocket Status': 'Connected' if st.session_state.websocket_client.is_connected() else 'Polling'
            }
            st.json(session_info)

def get_current_config() -> Dict[str, Any]:
    """
    Get the current configuration from sidebar settings.
    
    Returns:
        Dictionary containing current LLM config, agent config, and preferences
    """
    return {
        'llm_config': st.session_state.get('llm_config', {}),
        'agent_config': st.session_state.get('agent_config', {}),
        'system_prefs': st.session_state.get('system_prefs', {}),
        'quick_template': st.session_state.get('quick_template', None)
    }

def validate_config() -> Dict[str, List[str]]:
    """
    Validate the current configuration.
    
    Returns:
        Dictionary with 'errors' and 'warnings' lists
    """
    errors = []
    warnings = []
    
    # Check LLM configuration
    if 'llm_config' not in st.session_state or not st.session_state.llm_config:
        errors.append("No LLM model selected")
    else:
        llm_config = st.session_state.llm_config
        if llm_config.get('temperature', 0) > 0.9:
            warnings.append("High temperature may result in inconsistent outputs")
        if llm_config.get('max_tokens', 0) > llm_config.get('model_max_tokens', 4096):
            warnings.append("Max tokens exceeds model limit")
    
    # Check agent configuration
    if 'agent_config' not in st.session_state or not st.session_state.agent_config:
        errors.append("No agent template selected")
    else:
        agent_config = st.session_state.agent_config
        if not agent_config.get('selected_tools'):
            warnings.append("No tools selected for agent")
    
    # Check system preferences
    if 'system_prefs' not in st.session_state:
        warnings.append("No system preferences configured")
    else:
        prefs = st.session_state.system_prefs
        if prefs.get('update_frequency', 5) > 15:
            warnings.append("High update frequency may impact performance")
    
    return {
        'errors': errors,
        'warnings': warnings
    }