"""
WebSocket client for real-time updates with fallback to polling.
"""

import streamlit as st
import websocket
import json
import logging
import threading
import time
from collections import deque
from typing import Dict, Any, List, Optional, Callable
from datetime import datetime

from streamlit_ui.utils.constants import WS_CHANNELS, RETRY_CONFIG

logger = logging.getLogger(__name__)

class WebSocketClient:
    """WebSocket client for real-time communication with backend."""
    
    def __init__(self, base_url: str, auth_service, reconnect_interval: int = 5):
        """
        Initialize WebSocket client.
        
        Args:
            base_url: Base WebSocket URL
            auth_service: Authentication service instance
            reconnect_interval: Seconds between reconnection attempts
        """
        self.base_url = base_url.rstrip('/')
        self.auth_service = auth_service
        self.reconnect_interval = reconnect_interval
        
        # WebSocket connection
        self.ws = None
        self.connected = False
        self.reconnect_thread = None
        self.should_reconnect = False
        
        # Callbacks and data storage with memory management
        self.callbacks = {}
        self.job_logs = {}
        self.job_status_updates = {}
        self.project_updates = {}
        self.system_notifications = deque(maxlen=100)  # Fixed size
        
        # Memory management
        self.max_logs_per_job = 50
        self.max_updates_per_project = 20
        self.message_buffer = deque(maxlen=1000)
        
        # Connection lock for thread safety
        self.connection_lock = threading.Lock()
    
    def connect(self) -> bool:
        """
        Establish WebSocket connection.
        
        Returns:
            True if connection successful, False otherwise
        """
        with self.connection_lock:
            try:
                if self.connected:
                    return True
                
                # Get authentication token
                auth_headers = {}
                if self.auth_service.token:
                    auth_headers['Authorization'] = f"Bearer {self.auth_service.token}"
                
                # Create WebSocket URL
                ws_url = self.base_url.replace('http', 'ws')
                if not ws_url.startswith('ws'):
                    ws_url = f"ws://{self.base_url}"
                
                # Create WebSocket connection
                self.ws = websocket.WebSocketApp(
                    ws_url,
                    header=auth_headers,
                    on_open=self._on_open,
                    on_message=self._on_message,
                    on_error=self._on_error,
                    on_close=self._on_close
                )
                
                # Start WebSocket connection in a separate thread
                self.should_reconnect = True
                self.reconnect_thread = threading.Thread(target=self._run_websocket, daemon=True)
                self.reconnect_thread.start()
                
                # Wait for connection to establish
                for _ in range(10):  # Wait up to 10 seconds
                    if self.connected:
                        logger.info("WebSocket connected successfully")
                        return True
                    time.sleep(1)
                
                logger.warning("WebSocket connection timeout")
                return False
                
            except Exception as e:
                logger.error(f"Failed to connect WebSocket: {e}")
                return False
    
    def disconnect(self) -> None:
        """Disconnect WebSocket and cleanup."""
        with self.connection_lock:
            self.should_reconnect = False
            self.connected = False
            
            if self.ws:
                try:
                    self.ws.close()
                except:
                    pass
            
            if self.reconnect_thread and self.reconnect_thread.is_alive():
                self.reconnect_thread.join(timeout=5)
    
    def is_connected(self) -> bool:
        """
        Check if WebSocket is connected.
        
        Returns:
            True if connected, False otherwise
        """
        return self.connected and self.ws is not None
    
    def subscribe(self, channel: str, callback: Callable) -> bool:
        """
        Subscribe to a WebSocket channel.
        
        Args:
            channel: Channel name
            callback: Callback function to handle messages
            
        Returns:
            True if subscription successful, False otherwise
        """
        try:
            if not self.is_connected():
                logger.warning("WebSocket not connected, cannot subscribe")
                return False
            
            # Send subscription message
            subscribe_msg = {
                'action': 'subscribe',
                'channel': channel
            }
            
            self.ws.send(json.dumps(subscribe_msg))
            
            # Store callback
            if channel not in self.callbacks:
                self.callbacks[channel] = []
            self.callbacks[channel].append(callback)
            
            logger.info(f"Subscribed to channel: {channel}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to subscribe to {channel}: {e}")
            return False
    
    def unsubscribe(self, channel: str, callback: Callable = None) -> bool:
        """
        Unsubscribe from a WebSocket channel.
        
        Args:
            channel: Channel name
            callback: Specific callback to remove (optional)
            
        Returns:
            True if unsubscription successful, False otherwise
        """
        try:
            if not self.is_connected():
                return True  # Already disconnected
            
            # Send unsubscription message
            unsubscribe_msg = {
                'action': 'unsubscribe',
                'channel': channel
            }
            
            self.ws.send(json.dumps(unsubscribe_msg))
            
            # Remove callback
            if channel in self.callbacks:
                if callback:
                    if callback in self.callbacks[channel]:
                        self.callbacks[channel].remove(callback)
                else:
                    del self.callbacks[channel]
            
            logger.info(f"Unsubscribed from channel: {channel}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to unsubscribe from {channel}: {e}")
            return False
    
    def send_message(self, channel: str, message: Dict[str, Any]) -> bool:
        """
        Send a message to a specific channel.
        
        Args:
            channel: Target channel
            message: Message data
            
        Returns:
            True if sent successfully, False otherwise
        """
        try:
            if not self.is_connected():
                logger.warning("WebSocket not connected, cannot send message")
                return False
            
            message['channel'] = channel
            message['timestamp'] = datetime.now().isoformat()
            
            self.ws.send(json.dumps(message))
            return True
            
        except Exception as e:
            logger.error(f"Failed to send message to {channel}: {e}")
            return False
    
    def get_job_logs(self, job_id: str) -> List[Dict[str, Any]]:
        """
        Get cached logs for a specific job.
        
        Args:
            job_id: Job ID
            
        Returns:
            List of log entries
        """
        return self.job_logs.get(job_id, [])
    
    def get_job_status_updates(self, job_id: str) -> Optional[Dict[str, Any]]:
        """
        Get latest status update for a job.
        
        Args:
            job_id: Job ID
            
        Returns:
            Latest status update or None
        """
        return self.job_status_updates.get(job_id)
    
    def get_project_updates(self, project_id: str) -> List[Dict[str, Any]]:
        """
        Get updates for a specific project.
        
        Args:
            project_id: Project ID
            
        Returns:
            List of project updates
        """
        return self.project_updates.get(project_id, [])
    
    def get_system_notifications(self) -> List[Dict[str, Any]]:
        """
        Get recent system notifications.
        
        Returns:
            List of system notifications
        """
        return self.system_notifications
    
    # Private methods
    def _run_websocket(self) -> None:
        """Run WebSocket connection in a separate thread."""
        while self.should_reconnect:
            try:
                # Run WebSocket with timeout
                self.ws.run_forever(
                    ping_interval=30,
                    ping_timeout=10,
                    reconnect_interval=self.reconnect_interval
                )
            except Exception as e:
                logger.error(f"WebSocket runtime error: {e}")
            
            # If we should reconnect, wait before trying again
            if self.should_reconnect:
                logger.info(f"Attempting to reconnect WebSocket in {self.reconnect_interval}s...")
                time.sleep(self.reconnect_interval)
    
    def _on_open(self, ws) -> None:
        """Handle WebSocket connection opened."""
        logger.info("WebSocket connection opened")
        self.connected = True
        
        # Subscribe to default channels
        self._subscribe_to_default_channels()
        
        # Notify callbacks
        self._notify_callbacks('connection', {'status': 'connected'})
    
    def _on_message(self, ws, message: str) -> None:
        """Handle incoming WebSocket messages."""
        try:
            data = json.loads(message)
            channel = data.get('channel', 'unknown')
            message_type = data.get('type', 'unknown')
            
            logger.debug(f"Received WebSocket message on {channel}: {message_type}")
            
            # Handle different message types
            if channel == WS_CHANNELS['JOB_LOGS']:
                self._handle_job_log_message(data)
            elif channel == WS_CHANNELS['JOB_STATUS']:
                self._handle_job_status_message(data)
            elif channel == WS_CHANNELS['JOB_PROGRESS']:
                self._handle_job_progress_message(data)
            elif channel == WS_CHANNELS['PROJECT_UPDATES']:
                self._handle_project_update_message(data)
            elif channel == WS_CHANNELS['SYSTEM_NOTIFICATIONS']:
                self._handle_system_notification_message(data)
            elif channel == WS_CHANNELS['ERROR_ALERTS']:
                self._handle_error_alert_message(data)
            
            # Notify callbacks
            self._notify_callbacks(channel, data)
            
        except json.JSONDecodeError as e:
            logger.error(f"Failed to parse WebSocket message: {e}")
        except Exception as e:
            logger.error(f"Error handling WebSocket message: {e}")
    
    def _on_error(self, ws, error: Exception) -> None:
        """Handle WebSocket errors."""
        logger.error(f"WebSocket error: {error}")
        self._notify_callbacks('error', {'error': str(error)})
    
    def _on_close(self, ws, close_status_code: int, close_msg: str) -> None:
        """Handle WebSocket connection closed."""
        logger.info(f"WebSocket connection closed: {close_status_code} - {close_msg}")
        self.connected = False
        self._notify_callbacks('connection', {'status': 'disconnected'})
    
    def _subscribe_to_default_channels(self) -> None:
        """Subscribe to default channels after connection."""
        default_channels = [
            WS_CHANNELS['JOB_STATUS'],
            WS_CHANNELS['JOB_LOGS'],
            WS_CHANNELS['PROJECT_UPDATES'],
            WS_CHANNELS['SYSTEM_NOTIFICATIONS']
        ]
        
        for channel in default_channels:
            self.subscribe(channel, lambda msg, ch=channel: None)
    
    def _handle_job_log_message(self, data: Dict[str, Any]) -> None:
        """Handle job log message with memory optimization."""
        job_id = data.get('job_id')
        if job_id:
            if job_id not in self.job_logs:
                self.job_logs[job_id] = deque(maxlen=self.max_logs_per_job)
            
            log_entry = {
                'timestamp': data.get('timestamp', datetime.now().isoformat()),
                'level': data.get('level', 'INFO'),
                'message': data.get('message', ''),
                'source': data.get('source', 'job')
            }
            
            self.job_logs[job_id].append(log_entry)
    
    def _handle_job_status_message(self, data: Dict[str, Any]) -> None:
        """Handle job status message."""
        job_id = data.get('job_id')
        if job_id:
            self.job_status_updates[job_id] = {
                'status': data.get('status'),
                'progress': data.get('progress', 0),
                'updated_at': data.get('timestamp', datetime.now().isoformat()),
                'message': data.get('message', '')
            }
    
    def _handle_job_progress_message(self, data: Dict[str, Any]) -> None:
        """Handle job progress message."""
        job_id = data.get('job_id')
        if job_id:
            if job_id not in self.job_status_updates:
                self.job_status_updates[job_id] = {}
            
            self.job_status_updates[job_id].update({
                'progress': data.get('progress', 0),
                'updated_at': data.get('timestamp', datetime.now().isoformat()),
                'task_progress': data.get('task_progress', {})
            })
    
    def _handle_project_update_message(self, data: Dict[str, Any]) -> None:
        """Handle project update message with memory optimization."""
        project_id = data.get('project_id')
        if project_id:
            if project_id not in self.project_updates:
                self.project_updates[project_id] = deque(maxlen=self.max_updates_per_project)
            
            update = {
                'type': data.get('update_type'),
                'data': data.get('data', {}),
                'timestamp': data.get('timestamp', datetime.now().isoformat())
            }
            
            self.project_updates[project_id].append(update)
    
    def _handle_system_notification_message(self, data: Dict[str, Any]) -> None:
        """Handle system notification message with memory optimization."""
        notification = {
            'type': data.get('notification_type'),
            'message': data.get('message'),
            'severity': data.get('severity', 'info'),
            'timestamp': data.get('timestamp', datetime.now().isoformat()),
            'data': data.get('data', {})
        }
        
        self.system_notifications.append(notification)
        # No need to manually trim - deque maxlen handles this automatically
    
    def _handle_error_alert_message(self, data: Dict[str, Any]) -> None:
        """Handle error alert message."""
        # Add error notification to system notifications
        error_notification = {
            'type': 'error_alert',
            'message': data.get('message', 'System error occurred'),
            'severity': 'error',
            'timestamp': data.get('timestamp', datetime.now().isoformat()),
            'error_details': data.get('error_details', {})
        }
        
        self.system_notifications.append(error_notification)
        
        # Also log the error
        logger.error(f"System error alert: {data.get('message')}")
    
    def _notify_callbacks(self, channel: str, data: Dict[str, Any]) -> None:
        """Notify callbacks for a specific channel."""
        if channel in self.callbacks:
            # Add to message buffer for memory management
            self.message_buffer.append({
                'channel': channel,
                'data': data,
                'timestamp': datetime.now().isoformat()
            })
            
            for callback in self.callbacks[channel]:
                try:
                    callback(data)
                except Exception as e:
                    logger.error(f"Callback error for channel {channel}: {e}")
    
    def cleanup_memory(self) -> None:
        """Cleanup memory by removing old data and old jobs/projects."""
        current_time = datetime.now()
        
        # Clean up old job logs (jobs not seen for 1 hour)
        cutoff_time = current_time.timestamp() - 3600
        jobs_to_remove = []
        
        for job_id, logs in self.job_logs.items():
            if logs:
                last_activity = datetime.fromisoformat(logs[-1]['timestamp']).timestamp()
                if last_activity < cutoff_time:
                    jobs_to_remove.append(job_id)
        
        for job_id in jobs_to_remove:
            del self.job_logs[job_id]
            if job_id in self.job_status_updates:
                del self.job_status_updates[job_id]
        
        # Clean up old project updates (projects not seen for 2 hours)
        project_cutoff = current_time.timestamp() - 7200
        projects_to_remove = []
        
        for project_id, updates in self.project_updates.items():
            if updates:
                last_activity = datetime.fromisoformat(updates[-1]['timestamp']).timestamp()
                if last_activity < project_cutoff:
                    projects_to_remove.append(project_id)
        
        for project_id in projects_to_remove:
            del self.project_updates[project_id]
        
        # Clean up message buffer
        buffer_cutoff = current_time.timestamp() - 1800  # 30 minutes
        self.message_buffer = deque(
            [msg for msg in self.message_buffer if 
             datetime.fromisoformat(msg['timestamp']).timestamp() > buffer_cutoff],
            maxlen=1000
        )
        
        logger.info(f"Cleaned up {len(jobs_to_remove)} jobs, {len(projects_to_remove)} projects")
    
    def get_memory_stats(self) -> Dict[str, Any]:
        """Get memory usage statistics."""
        return {
            'active_jobs': len(self.job_logs),
            'active_projects': len(self.project_updates),
            'cached_logs': sum(len(logs) for logs in self.job_logs.values()),
            'cached_updates': sum(len(updates) for updates in self.project_updates.values()),
            'notifications': len(self.system_notifications),
            'buffered_messages': len(self.message_buffer),
            'total_memory_items': (
                sum(len(logs) for logs in self.job_logs.values()) +
                sum(len(updates) for updates in self.project_updates.values()) +
                len(self.system_notifications) +
                len(self.message_buffer)
            )
        }

# Mock WebSocket implementation for development
class MockWebSocketClient:
    """Mock WebSocket client for development when WebSocket is not available."""
    
    def __init__(self, base_url: str, auth_service, reconnect_interval: int = 5):
        self.base_url = base_url
        self.auth_service = auth_service
        self.reconnect_interval = reconnect_interval
        self.connected = True  # Mock is always "connected"
        
        # Mock data storage with memory management
        self.job_logs = {}
        self.job_status_updates = {}
        self.project_updates = {}
        self.system_notifications = deque(maxlen=100)
        
        # Memory management
        self.max_logs_per_job = 50
        self.max_updates_per_project = 20
        self.message_buffer = deque(maxlen=1000)
        
        # Start mock data generation
        self._start_mock_data_generation()
    
    def connect(self) -> bool:
        """Mock connect method."""
        return True
    
    def disconnect(self) -> None:
        """Mock disconnect method."""
        pass
    
    def is_connected(self) -> bool:
        """Mock is_connected method."""
        return self.connected
    
    def subscribe(self, channel: str, callback: Callable = None) -> bool:
        """Mock subscribe method."""
        return True
    
    def unsubscribe(self, channel: str, callback: Callable = None) -> bool:
        """Mock unsubscribe method."""
        return True
    
    def send_message(self, channel: str, message: Dict[str, Any]) -> bool:
        """Mock send_message method."""
        return True
    
    def get_job_logs(self, job_id: str) -> List[Dict[str, Any]]:
        """Get mock job logs."""
        if job_id not in self.job_logs:
            self.job_logs[job_id] = [
                {
                    'timestamp': datetime.now().isoformat(),
                    'level': 'INFO',
                    'message': f'Mock log entry for job {job_id}',
                    'source': 'mock'
                }
            ]
        return self.job_logs[job_id]
    
    def get_job_status_updates(self, job_id: str) -> Optional[Dict[str, Any]]:
        """Get mock job status."""
        if job_id not in self.job_status_updates:
            self.job_status_updates[job_id] = {
                'status': 'running',
                'progress': 50,
                'updated_at': datetime.now().isoformat(),
                'message': 'Mock status update'
            }
        return self.job_status_updates[job_id]
    
    def get_project_updates(self, project_id: str) -> List[Dict[str, Any]]:
        """Get mock project updates."""
        if project_id not in self.project_updates:
            self.project_updates[project_id] = [
                {
                    'type': 'mock_update',
                    'data': {'message': 'Mock project update'},
                    'timestamp': datetime.now().isoformat()
                }
            ]
        return self.project_updates[project_id]
    
    def get_system_notifications(self) -> List[Dict[str, Any]]:
        """Get mock system notifications."""
        return list(self.system_notifications)
    
    def cleanup_memory(self) -> None:
        """Mock cleanup memory method."""
        # Clean up old job logs
        current_time = datetime.now()
        cutoff_time = current_time.timestamp() - 3600
        
        jobs_to_remove = []
        for job_id, logs in self.job_logs.items():
            if logs:
                last_activity = datetime.fromisoformat(logs[-1]['timestamp']).timestamp()
                if last_activity < cutoff_time:
                    jobs_to_remove.append(job_id)
        
        for job_id in jobs_to_remove:
            del self.job_logs[job_id]
            if job_id in self.job_status_updates:
                del self.job_status_updates[job_id]
        
        # Clean up old project updates
        project_cutoff = current_time.timestamp() - 7200
        projects_to_remove = []
        
        for project_id, updates in self.project_updates.items():
            if updates:
                last_activity = datetime.fromisoformat(updates[-1]['timestamp']).timestamp()
                if last_activity < project_cutoff:
                    projects_to_remove.append(project_id)
        
        for project_id in projects_to_remove:
            del self.project_updates[project_id]
    
    def get_memory_stats(self) -> Dict[str, Any]:
        """Get mock memory statistics."""
        return {
            'active_jobs': len(self.job_logs),
            'active_projects': len(self.project_updates),
            'cached_logs': sum(len(logs) for logs in self.job_logs.values()),
            'cached_updates': sum(len(updates) for updates in self.project_updates.values()),
            'notifications': len(self.system_notifications),
            'buffered_messages': len(self.message_buffer),
            'total_memory_items': (
                sum(len(logs) for logs in self.job_logs.values()) +
                sum(len(updates) for updates in self.project_updates.values()) +
                len(self.system_notifications) +
                len(self.message_buffer)
            )
        }
    
    def _start_mock_data_generation(self) -> None:
        """Start generating mock data."""
        def generate_mock_data():
            while True:
                try:
                    # Generate random mock notifications
                    import random
                    
                    if random.random() < 0.3:  # 30% chance every cycle
                        notification = {
                            'type': 'mock_notification',
                            'message': f'Mock system notification at {datetime.now().strftime("%H:%M:%S")}',
                            'severity': random.choice(['info', 'warning', 'success']),
                            'timestamp': datetime.now().isoformat()
                        }
                        
                        self.system_notifications.append(notification)
                        
                        # Keep only last 50 notifications
                        if len(self.system_notifications) > 50:
                            self.system_notifications = self.system_notifications[-50:]
                    
                    time.sleep(10)  # Generate data every 10 seconds
                    
                except Exception as e:
                    logger.error(f"Mock data generation error: {e}")
                    time.sleep(10)
        
        # Start mock data generation in background thread
        mock_thread = threading.Thread(target=generate_mock_data, daemon=True)
        mock_thread.start()

# Factory function to create the appropriate WebSocket client
def create_websocket_client(base_url: str, auth_service, use_mock: bool = False) -> Union[WebSocketClient, MockWebSocketClient]:
    """
    Create a WebSocket client (real or mock).
    
    Args:
        base_url: Base WebSocket URL
        auth_service: Authentication service
        use_mock: Whether to use mock client
        
    Returns:
        WebSocket client instance
    """
    if use_mock:
        return MockWebSocketClient(base_url, auth_service)
    else:
        return WebSocketClient(base_url, auth_service)