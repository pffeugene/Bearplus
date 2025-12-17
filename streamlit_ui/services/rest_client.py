"""
REST client service for making API requests to the backend.
"""

import streamlit as st
import requests
import logging
from typing import Dict, Any, List, Optional, Union
import time
import json

from streamlit_ui.utils.constants import ENDPOINTS, RETRY_CONFIG

logger = logging.getLogger(__name__)

class RESTClient:
    """Service for making REST API requests to the backend."""
    
    def __init__(self, base_url: str, auth_service):
        """
        Initialize REST client.
        
        Args:
            base_url: Base URL of the backend API
            auth_service: Authentication service instance
        """
        self.base_url = base_url.rstrip('/')
        self.auth_service = auth_service
        self.session = requests.Session()
        self.session.headers.update({
            'Content-Type': 'application/json',
            'User-Agent': 'Streamlit-UI/1.0'
        })
    
    def _make_request(self, method: str, endpoint: str, **kwargs) -> Dict[str, Any]:
        """
        Make an HTTP request with retry logic and error handling.
        
        Args:
            method: HTTP method (GET, POST, PUT, DELETE, etc.)
            endpoint: API endpoint path
            **kwargs: Additional arguments for requests
            
        Returns:
            Response data dictionary
        """
        url = f"{self.base_url}{endpoint}"
        
        # Add authentication headers
        auth_headers = self.auth_service.get_auth_headers()
        if 'headers' not in kwargs:
            kwargs['headers'] = {}
        kwargs['headers'].update(auth_headers)
        
        # Add timeout
        if 'timeout' not in kwargs:
            kwargs['timeout'] = RETRY_CONFIG['HTTP_TIMEOUT']
        
        last_exception = None
        
        # Retry logic
        for attempt in range(RETRY_CONFIG['MAX_RETRIES']):
            try:
                response = self.session.request(method, url, **kwargs)
                
                # Check if response indicates server is unavailable
                if response.status_code == 503:
                    if attempt < RETRY_CONFIG['MAX_RETRIES'] - 1:
                        wait_time = RETRY_CONFIG['RETRY_DELAY'] * (RETRY_CONFIG['BACKOFF_FACTOR'] ** attempt)
                        logger.warning(f"Server unavailable, retrying in {wait_time}s...")
                        time.sleep(wait_time)
                        continue
                
                # Parse response
                try:
                    data = response.json()
                except:
                    data = {'success': False, 'message': f'Invalid JSON response: {response.text}'}
                
                # Check for HTTP errors
                if response.status_code >= 400:
                    return {
                        'success': False,
                        'message': data.get('message', f'HTTP {response.status_code}'),
                        'status_code': response.status_code,
                        'data': data
                    }
                
                return {
                    'success': True,
                    'data': data,
                    'status_code': response.status_code
                }
                
            except requests.exceptions.Timeout as e:
                last_exception = e
                if attempt < RETRY_CONFIG['MAX_RETRIES'] - 1:
                    wait_time = RETRY_CONFIG['RETRY_DELAY'] * (RETRY_CONFIG['BACKOFF_FACTOR'] ** attempt)
                    time.sleep(wait_time)
                    continue
                
            except requests.exceptions.ConnectionError as e:
                last_exception = e
                logger.warning(f"Connection error, retrying: {e}")
                if attempt < RETRY_CONFIG['MAX_RETRIES'] - 1:
                    wait_time = RETRY_CONFIG['RETRY_DELAY'] * (RETRY_CONFIG['BACKOFF_FACTOR'] ** attempt)
                    time.sleep(wait_time)
                    continue
                
            except Exception as e:
                last_exception = e
                logger.error(f"Request failed: {e}")
                break
        
        # All retries failed
        return {
            'success': False,
            'message': f'Request failed after {RETRY_CONFIG["MAX_RETRIES"]} attempts: {str(last_exception)}',
            'data': None
        }
    
    # Project-related methods
    def get_projects(self) -> Dict[str, Any]:
        """Get list of all projects."""
        return self._make_request('GET', ENDPOINTS['projects_list'])
    
    def create_project(self, project_data: Dict[str, Any]) -> Dict[str, Any]:
        """Create a new project."""
        return self._make_request('POST', ENDPOINTS['projects_create'], json=project_data)
    
    def get_project(self, project_id: str) -> Dict[str, Any]:
        """Get a specific project."""
        endpoint = ENDPOINTS['projects_get'].format(project_id=project_id)
        return self._make_request('GET', endpoint)
    
    def update_project(self, project_id: str, project_data: Dict[str, Any]) -> Dict[str, Any]:
        """Update a project."""
        endpoint = ENDPOINTS['projects_update'].format(project_id=project_id)
        return self._make_request('PUT', endpoint, json=project_data)
    
    def delete_project(self, project_id: str) -> Dict[str, Any]:
        """Delete a project."""
        endpoint = ENDPOINTS['projects_delete'].format(project_id=project_id)
        return self._make_request('DELETE', endpoint)
    
    def duplicate_project(self, project_id: str) -> Dict[str, Any]:
        """Duplicate a project."""
        endpoint = f"{ENDPOINTS['projects_get'].format(project_id=project_id)}/duplicate"
        return self._make_request('POST', endpoint)
    
    def resume_project(self, project_id: str) -> Dict[str, Any]:
        """Resume a paused project."""
        endpoint = f"{ENDPOINTS['projects_get'].format(project_id=project_id)}/resume"
        return self._make_request('POST', endpoint)
    
    def start_project(self, project_id: str) -> Dict[str, Any]:
        """Start a project."""
        endpoint = f"{ENDPOINTS['projects_get'].format(project_id=project_id)}/start"
        return self._make_request('POST', endpoint)
    
    # Job-related methods
    def get_active_jobs(self) -> Dict[str, Any]:
        """Get list of active jobs."""
        return self._make_request('GET', ENDPOINTS['jobs_list'])
    
    def create_job(self, job_data: Dict[str, Any]) -> Dict[str, Any]:
        """Create a new job."""
        return self._make_request('POST', ENDPOINTS['jobs_create'], json=job_data)
    
    def get_job(self, job_id: str) -> Dict[str, Any]:
        """Get a specific job."""
        endpoint = ENDPOINTS['jobs_get'].format(job_id=job_id)
        return self._make_request('GET', endpoint)
    
    def start_job(self, job_id: str) -> Dict[str, Any]:
        """Start a job."""
        endpoint = f"{ENDPOINTS['jobs_get'].format(job_id=job_id)}/start"
        return self._make_request('POST', endpoint)
    
    def pause_job(self, job_id: str) -> Dict[str, Any]:
        """Pause a job."""
        endpoint = f"{ENDPOINTS['jobs_get'].format(job_id=job_id)}/pause"
        return self._make_request('POST', endpoint)
    
    def cancel_job(self, job_id: str) -> Dict[str, Any]:
        """Cancel a job."""
        endpoint = ENDPOINTS['jobs_cancel'].format(job_id=job_id)
        return self._make_request('POST', endpoint)
    
    def get_job_logs(self, job_id: str) -> Dict[str, Any]:
        """Get logs for a job."""
        endpoint = ENDPOINTS['jobs_logs'].format(job_id=job_id)
        return self._make_request('GET', endpoint)
    
    # Output-related methods
    def get_outputs(self, project_id: Optional[str] = None) -> Dict[str, Any]:
        """Get outputs, optionally filtered by project."""
        if project_id:
            endpoint = f"{ENDPOINTS['projects_get'].format(project_id=project_id)}/outputs"
        else:
            endpoint = "/api/outputs"
        return self._make_request('GET', endpoint)
    
    def download_output(self, output_id: str) -> Dict[str, Any]:
        """Download a specific output."""
        endpoint = f"/api/outputs/{output_id}/download"
        return self._make_request('GET', endpoint)
    
    def download_all_outputs(self) -> Dict[str, Any]:
        """Download all outputs as a zip file."""
        endpoint = "/api/outputs/download-all"
        return self._make_request('GET', endpoint)
    
    def delete_output(self, output_id: str) -> Dict[str, Any]:
        """Delete a specific output."""
        endpoint = f"/api/outputs/{output_id}"
        return self._make_request('DELETE', endpoint)
    
    def cleanup_old_outputs(self, days: int = 30) -> Dict[str, Any]:
        """Clean up old outputs."""
        endpoint = f"/api/outputs/cleanup?days={days}"
        return self._make_request('POST', endpoint)
    
    # Batch operations
    def launch_batch_projects(self, project_briefs: List[str], priority: str = 'Normal') -> Dict[str, Any]:
        """Launch multiple projects in batch."""
        return self._make_request('POST', ENDPOINTS['batch_launch'], json={
            'project_briefs': project_briefs,
            'priority': priority
        })
    
    def get_batch_status(self, batch_id: str) -> Dict[str, Any]:
        """Get status of a batch operation."""
        endpoint = ENDPOINTS['batch_status'].format(batch_id=batch_id)
        return self._make_request('GET', endpoint)
    
    # Admin methods
    def generate_system_report(self) -> Dict[str, Any]:
        """Generate a system report."""
        return self._make_request('GET', ENDPOINTS['admin_reports'])
    
    def clear_all_caches(self) -> Dict[str, Any]:
        """Clear all system caches."""
        endpoint = f"{ENDPOINTS['admin_system']}/clear-cache"
        return self._make_request('POST', endpoint)
    
    def cleanup_old_projects(self, cutoff_days: int) -> Dict[str, Any]:
        """Clean up old projects."""
        endpoint = ENDPOINTS['admin_cleanup']
        return self._make_request('POST', endpoint, json={'cutoff_days': cutoff_days})
    
    def get_recent_errors(self, limit: int = 50) -> Dict[str, Any]:
        """Get recent system errors."""
        endpoint = f"{ENDPOINTS['admin_errors']}?limit={limit}"
        return self._make_request('GET', endpoint)
    
    # Utility methods
    def health_check(self) -> bool:
        """Check if the backend is healthy."""
        try:
            response = self._make_request('GET', '/health')
            return response['success']
        except:
            return False
    
    def get_server_info(self) -> Dict[str, Any]:
        """Get server information."""
        return self._make_request('GET', '/info')
    
    def test_connection(self) -> Dict[str, Any]:
        """Test the connection to the backend."""
        start_time = time.time()
        
        try:
            response = self._make_request('GET', '/health')
            response_time = time.time() - start_time
            
            return {
                'success': response['success'],
                'response_time': response_time,
                'status': 'Connected' if response['success'] else 'Disconnected',
                'message': response.get('message', '')
            }
        except Exception as e:
            response_time = time.time() - start_time
            return {
                'success': False,
                'response_time': response_time,
                'status': 'Error',
                'message': str(e)
            }

# Mock data for development when backend is not available
def get_mock_projects() -> List[Dict[str, Any]]:
    """Get mock projects for development."""
    return [
        {
            'id': 'proj_001',
            'name': 'E-commerce Platform',
            'brief': 'Build a modern e-commerce platform with React frontend and Node.js backend',
            'status': 'completed',
            'priority': 'High',
            'progress': 100,
            'created_at': '2024-01-15T10:30:00Z',
            'updated_at': '2024-01-20T15:45:00Z',
            'created_by': 'demo_user',
            'tags': ['web', 'ecommerce', 'react'],
            'outputs': [
                {
                    'id': 'out_001',
                    'type': 'PRD',
                    'name': 'Product Requirements Document',
                    'status': 'completed',
                    'size_bytes': 102400,
                    'created_at': '2024-01-15T11:00:00Z'
                },
                {
                    'id': 'out_002',
                    'type': 'CODE_BUNDLE',
                    'name': 'Frontend Code',
                    'status': 'completed',
                    'size_bytes': 2048576,
                    'created_at': '2024-01-16T14:20:00Z'
                }
            ]
        },
        {
            'id': 'proj_002',
            'name': 'Mobile Banking App',
            'brief': 'Create a secure mobile banking application with biometric authentication',
            'status': 'active',
            'priority': 'Critical',
            'progress': 65,
            'created_at': '2024-01-10T09:15:00Z',
            'updated_at': '2024-01-22T16:30:00Z',
            'created_by': 'demo_user',
            'tags': ['mobile', 'banking', 'security'],
            'outputs': [
                {
                    'id': 'out_003',
                    'type': 'ARCHITECTURE',
                    'name': 'System Architecture',
                    'status': 'completed',
                    'size_bytes': 512000,
                    'created_at': '2024-01-11T10:00:00Z'
                }
            ]
        }
    ]

def get_mock_jobs() -> List[Dict[str, Any]]:
    """Get mock jobs for development."""
    return [
        {
            'id': 'job_001',
            'name': 'Generate PRD for Project',
            'status': 'running',
            'progress': 75,
            'created_at': '2024-01-22T10:00:00Z',
            'updated_at': '2024-01-22T16:45:00Z',
            'priority': 'Normal',
            'tasks': [
                {'name': 'Analyze requirements', 'status': 'completed', 'progress': 100},
                {'name': 'Generate document structure', 'status': 'completed', 'progress': 100},
                {'name': 'Write detailed requirements', 'status': 'running', 'progress': 50}
            ]
        },
        {
            'id': 'job_002',
            'name': 'Code Generation',
            'status': 'pending',
            'progress': 0,
            'created_at': '2024-01-22T11:00:00Z',
            'updated_at': '2024-01-22T11:00:00Z',
            'priority': 'High'
        }
    ]

def get_mock_outputs() -> List[Dict[str, Any]]:
    """Get mock outputs for development."""
    return [
        {
            'id': 'out_001',
            'type': 'PRD',
            'name': 'Product Requirements Document',
            'status': 'completed',
            'size_bytes': 102400,
            'content': '# Product Requirements Document\n\nThis is a mock PRD for demonstration purposes.',
            'created_at': '2024-01-15T11:00:00Z'
        },
        {
            'id': 'out_002',
            'type': 'CODE_BUNDLE',
            'name': 'Frontend Code',
            'status': 'completed',
            'size_bytes': 2048576,
            'files': [
                {
                    'name': 'main.js',
                    'content': 'console.log("Hello World");',
                    'size_bytes': 1024
                },
                {
                    'name': 'index.html',
                    'content': '<html><body><h1>Hello World</h1></body></html>',
                    'size_bytes': 512
                }
            ],
            'created_at': '2024-01-16T14:20:00Z'
        }
    ]