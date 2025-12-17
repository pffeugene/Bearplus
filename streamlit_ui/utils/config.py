"""
Configuration management for Streamlit UI application.
"""

import os
from typing import Dict, Any
import yaml
import json

def load_config(config_path: str = None) -> Dict[str, Any]:
    """
    Load configuration from various sources.
    
    Priority order:
    1. Environment variables
    2. config.yaml file
    3. Default values
    
    Args:
        config_path: Optional path to config file
        
    Returns:
        Configuration dictionary
    """
    config = {}
    
    # Default configuration
    default_config = {
        'backend_url': os.getenv('BACKEND_URL', 'http://localhost:8000'),
        'websocket_url': os.getenv('WEBSOCKET_URL', 'ws://localhost:8000'),
        'auth_enabled': os.getenv('AUTH_ENABLED', 'true').lower() == 'true',
        'api_key_required': os.getenv('API_KEY_REQUIRED', 'false').lower() == 'true',
        'max_projects_per_user': int(os.getenv('MAX_PROJECTS_PER_USER', '50')),
        'session_timeout': int(os.getenv('SESSION_TIMEOUT', '3600')),
        'enable_metrics': os.getenv('ENABLE_METRICS', 'true').lower() == 'true',
        'metrics_port': int(os.getenv('METRICS_PORT', '8080')),
        'log_level': os.getenv('LOG_LEVEL', 'INFO'),
        'ui_theme': os.getenv('UI_THEME', 'light'),
        'websocket_reconnect_interval': int(os.getenv('WEBSOCKET_RECONNECT_INTERVAL', '5')),
        'polling_interval': int(os.getenv('POLLING_INTERVAL', '5')),
        'max_file_size_mb': int(os.getenv('MAX_FILE_SIZE_MB', '100')),
        'allowed_file_types': ['txt', 'pdf', 'docx', 'png', 'jpg', 'jpeg', 'py', 'js', 'html', 'css'],
        'enable_batch_operations': os.getenv('ENABLE_BATCH_OPERATIONS', 'true').lower() == 'true',
        'enable_admin_actions': os.getenv('ENABLE_ADMIN_ACTIONS', 'false').lower() == 'true',
    }
    
    config.update(default_config)
    
    # Load from config file if provided
    if config_path and os.path.exists(config_path):
        try:
            with open(config_path, 'r') as f:
                if config_path.endswith('.yaml') or config_path.endswith('.yml'):
                    file_config = yaml.safe_load(f)
                elif config_path.endswith('.json'):
                    file_config = json.load(f)
                else:
                    raise ValueError(f"Unsupported config file format: {config_path}")
                
                config.update(file_config)
        except Exception as e:
            print(f"Warning: Could not load config file {config_path}: {e}")
    
    return config

def get_llm_models() -> list:
    """Get available LLM models."""
    return [
        {
            'id': 'gpt-4',
            'name': 'GPT-4',
            'provider': 'OpenAI',
            'description': 'Most capable model for complex reasoning',
            'max_tokens': 8192,
            'cost_per_1k': 0.03
        },
        {
            'id': 'gpt-3.5-turbo',
            'name': 'GPT-3.5 Turbo',
            'provider': 'OpenAI',
            'description': 'Fast and efficient for most tasks',
            'max_tokens': 4096,
            'cost_per_1k': 0.002
        },
        {
            'id': 'claude-3-sonnet',
            'name': 'Claude 3 Sonnet',
            'provider': 'Anthropic',
            'description': 'Excellent for analysis and writing',
            'max_tokens': 8192,
            'cost_per_1k': 0.015
        },
        {
            'id': 'claude-3-haiku',
            'name': 'Claude 3 Haiku',
            'provider': 'Anthropic',
            'description': 'Fast and cost-effective',
            'max_tokens': 8192,
            'cost_per_1k': 0.001
        },
        {
            'id': 'local-llama',
            'name': 'Local Llama 2',
            'provider': 'Local',
            'description': 'Self-hosted model for privacy',
            'max_tokens': 4096,
            'cost_per_1k': 0.0
        }
    ]

def get_agent_templates() -> Dict[str, Dict[str, Any]]:
    """Get predefined agent templates."""
    return {
        'software_engineer': {
            'name': 'Software Engineer',
            'description': 'Specialized in code generation and architecture',
            'system_prompt': 'You are an expert software engineer...',
            'tools': ['code_generator', 'file_manager', 'git_integration'],
            'temperature': 0.7,
            'max_iterations': 10
        },
        'project_manager': {
            'name': 'Project Manager',
            'description': 'Specialized in project planning and coordination',
            'system_prompt': 'You are an expert project manager...',
            'tools': ['task_scheduler', 'resource_manager', 'timeline_planner'],
            'temperature': 0.5,
            'max_iterations': 5
        },
        'ui_designer': {
            'name': 'UI Designer',
            'description': 'Specialized in user interface design',
            'system_prompt': 'You are an expert UI/UX designer...',
            'tools': ['wireframe_generator', 'style_guide_creator', 'component_library'],
            'temperature': 0.9,
            'max_iterations': 8
        },
        'data_analyst': {
            'name': 'Data Analyst',
            'description': 'Specialized in data processing and analysis',
            'system_prompt': 'You are an expert data analyst...',
            'tools': ['data_processor', 'visualization_generator', 'statistical_analyzer'],
            'temperature': 0.3,
            'max_iterations': 6
        }
    }