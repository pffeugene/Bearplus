"""
Application constants for Streamlit UI.
"""

# App Information
APP_TITLE = "ProjectGen AI"
APP_VERSION = "1.0.0"
APP_DESCRIPTION = "AI-Powered Project Management & Generation System"

# Authentication Constants
AUTH_TOKEN_HEADER = "Authorization"
AUTH_TOKEN_PREFIX = "Bearer "
AUTH_COOKIE_NAME = "auth_token"
AUTH_SESSION_KEY = "user_session"

# API Endpoints
ENDPOINTS = {
    'auth_login': '/auth/login',
    'auth_logout': '/auth/logout',
    'auth_refresh': '/auth/refresh',
    'auth_verify': '/auth/verify',
    
    'projects_list': '/api/projects',
    'projects_create': '/api/projects',
    'projects_get': '/api/projects/{project_id}',
    'projects_delete': '/api/projects/{project_id}',
    'projects_update': '/api/projects/{project_id}',
    
    'jobs_list': '/api/jobs',
    'jobs_create': '/api/jobs',
    'jobs_get': '/api/jobs/{job_id}',
    'jobs_cancel': '/api/jobs/{job_id}/cancel',
    'jobs_logs': '/api/jobs/{job_id}/logs',
    
    'batch_launch': '/api/batch/launch',
    'batch_status': '/api/batch/{batch_id}',
    
    'admin_reports': '/api/admin/reports',
    'admin_system': '/api/admin/system',
    'admin_errors': '/api/admin/errors',
    'admin_cleanup': '/api/admin/cleanup',
    
    'metrics_prometheus': '/metrics'
}

# WebSocket Channels
WS_CHANNELS = {
    'JOB_STATUS': 'job.status',
    'JOB_LOGS': 'job.logs',
    'JOB_PROGRESS': 'job.progress',
    'PROJECT_UPDATES': 'project.updates',
    'SYSTEM_NOTIFICATIONS': 'system.notifications',
    'ERROR_ALERTS': 'error.alerts'
}

# UI Constants
UI_COLORS = {
    'primary': '#1f77b4',
    'secondary': '#ff7f0e',
    'success': '#2ca02c',
    'warning': '#ff9800',
    'error': '#d62728',
    'info': '#17a2b8',
    'light': '#f8f9fa',
    'dark': '#343a40'
}

UI_ICONS = {
    'project': '🚀',
    'job': '⚙️',
    'monitor': '📊',
    'history': '📚',
    'admin': '🔧',
    'success': '✅',
    'error': '❌',
    'warning': '⚠️',
    'info': 'ℹ️',
    'loading': '🔄',
    'auth': '🔐',
    'settings': '⚙️',
    'user': '👤',
    'logout': '🚪'
}

# Status Constants
JOB_STATUS = {
    'PENDING': 'pending',
    'RUNNING': 'running',
    'COMPLETED': 'completed',
    'FAILED': 'failed',
    'CANCELLED': 'cancelled',
    'PAUSED': 'paused'
}

PROJECT_STATUS = {
    'DRAFT': 'draft',
    'ACTIVE': 'active',
    'COMPLETED': 'completed',
    'ARCHIVED': 'archived',
    'CANCELLED': 'cancelled'
}

PRIORITY_LEVELS = ['Low', 'Normal', 'High', 'Critical']

# File and Content Types
FILE_TYPES = {
    'TEXT': ['txt', 'md', 'rst'],
    'DOCUMENT': ['pdf', 'docx', 'doc'],
    'CODE': ['py', 'js', 'html', 'css', 'json', 'yaml', 'yml', 'xml'],
    'IMAGE': ['png', 'jpg', 'jpeg', 'gif', 'svg'],
    'ARCHIVE': ['zip', 'tar', 'gz']
}

OUTPUT_TYPES = {
    'PRD': 'Product Requirements Document',
    'ARCHITECTURE': 'System Architecture',
    'CODE_BUNDLE': 'Source Code',
    'DESIGN_ASSETS': 'UI/UX Designs',
    'DOCUMENTATION': 'Technical Documentation',
    'TEST_SUITE': 'Test Cases'
}

# Validation Constants
VALIDATION = {
    'MIN_PROJECT_NAME_LENGTH': 3,
    'MAX_PROJECT_NAME_LENGTH': 100,
    'MIN_BRIEF_LENGTH': 10,
    'MAX_BRIEF_LENGTH': 10000,
    'MAX_USERNAME_LENGTH': 50,
    'MIN_PASSWORD_LENGTH': 8,
    'MAX_UPLOAD_SIZE_MB': 100
}

# Pagination
PAGINATION = {
    'DEFAULT_PAGE_SIZE': 20,
    'MAX_PAGE_SIZE': 100,
    'HISTORY_PAGE_SIZE': 50
}

# Retry and Timeout Settings
RETRY_CONFIG = {
    'MAX_RETRIES': 3,
    'RETRY_DELAY': 1.0,
    'BACKOFF_FACTOR': 2.0,
    'HTTP_TIMEOUT': 30,
    'WS_TIMEOUT': 10
}

# Metrics and Monitoring
METRICS_PREFIX = 'streamlit_app'
DEFAULT_METRICS_PORT = 8080

# Log Configuration
LOG_FORMAT = '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
LOG_LEVELS = ['DEBUG', 'INFO', 'WARNING', 'ERROR', 'CRITICAL']

# Session State Keys
SESSION_KEYS = {
    'USER_TOKEN': 'user_token',
    'USER_INFO': 'user_info',
    'CURRENT_PROJECT': 'current_project',
    'ACTIVE_JOBS': 'active_jobs',
    'PROJECTS_LIST': 'projects_list',
    'CONFIG': 'app_config',
    'WEBSOCKET_CONNECTED': 'websocket_connected',
    'LAST_POLL_TIME': 'last_poll_time',
    'METRICS_DATA': 'metrics_data',
    'ERROR_COUNT': 'error_count',
    'SUCCESS_COUNT': 'success_count'
}