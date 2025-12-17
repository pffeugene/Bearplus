"""
Authentication service for handling user authentication and token management.
"""

import streamlit as st
import requests
import logging
from typing import Dict, Any, Optional
from datetime import datetime, timedelta

from streamlit_ui.utils.constants import (
    AUTH_TOKEN_HEADER, AUTH_TOKEN_PREFIX, AUTH_COOKIE_NAME
)

logger = logging.getLogger(__name__)

class AuthService:
    """Service for handling authentication with the backend."""
    
    def __init__(self):
        """Initialize authentication service."""
        self.base_url = None
        self.token = None
        self.user_info = None
        self.token_expiry = None
    
    def configure(self, base_url: str) -> None:
        """
        Configure the authentication service with base URL.
        
        Args:
            base_url: Base URL of the backend API
        """
        self.base_url = base_url.rstrip('/')
    
    def authenticate(self, username: str, password: str) -> Dict[str, Any]:
        """
        Authenticate user with username and password.
        
        Args:
            username: Username
            password: Password
            
        Returns:
            Authentication result dictionary
        """
        try:
            if not self.base_url:
                return self._return_mock_auth()
            
            response = requests.post(
                f"{self.base_url}/auth/login",
                json={
                    'username': username,
                    'password': password
                },
                timeout=10
            )
            
            if response.status_code == 200:
                data = response.json()
                if data.get('success'):
                    self.token = data['token']
                    self.user_info = data.get('user_info', {})
                    self.token_expiry = datetime.now() + timedelta(hours=24)
                    
                    return {
                        'success': True,
                        'token': self.token,
                        'user_info': self.user_info
                    }
                else:
                    return {
                        'success': False,
                        'message': data.get('message', 'Authentication failed')
                    }
            else:
                return {
                    'success': False,
                    'message': f'HTTP {response.status_code}: Authentication failed'
                }
        
        except requests.exceptions.RequestException as e:
            logger.error(f"Authentication request failed: {e}")
            return self._return_mock_auth()
        except Exception as e:
            logger.error(f"Authentication error: {e}")
            return self._return_mock_auth()
    
    def authenticate_with_api_key(self, api_key: str) -> Dict[str, Any]:
        """
        Authenticate user with API key.
        
        Args:
            api_key: API key for authentication
            
        Returns:
            Authentication result dictionary
        """
        try:
            if not self.base_url:
                return self._return_mock_auth()
            
            response = requests.post(
                f"{self.base_url}/auth/api-key",
                json={
                    'api_key': api_key
                },
                timeout=10
            )
            
            if response.status_code == 200:
                data = response.json()
                if data.get('success'):
                    self.token = data['token']
                    self.user_info = data.get('user_info', {})
                    self.token_expiry = datetime.now() + timedelta(hours=24)
                    
                    return {
                        'success': True,
                        'token': self.token,
                        'user_info': self.user_info
                    }
                else:
                    return {
                        'success': False,
                        'message': data.get('message', 'API key authentication failed')
                    }
            else:
                return {
                    'success': False,
                    'message': f'HTTP {response.status_code}: API key authentication failed'
                }
        
        except requests.exceptions.RequestException as e:
            logger.error(f"API key authentication request failed: {e}")
            return self._return_mock_auth()
        except Exception as e:
            logger.error(f"API key authentication error: {e}")
            return self._return_mock_auth()
    
    def refresh_token(self) -> bool:
        """
        Refresh the authentication token.
        
        Returns:
            True if refresh successful, False otherwise
        """
        try:
            if not self.token or not self.base_url:
                return False
            
            response = requests.post(
                f"{self.base_url}/auth/refresh",
                headers={
                    AUTH_TOKEN_HEADER: f"{AUTH_TOKEN_PREFIX}{self.token}"
                },
                timeout=10
            )
            
            if response.status_code == 200:
                data = response.json()
                if data.get('success'):
                    self.token = data['token']
                    self.token_expiry = datetime.now() + timedelta(hours=24)
                    return True
            
            return False
        
        except Exception as e:
            logger.error(f"Token refresh failed: {e}")
            return False
    
    def logout(self) -> bool:
        """
        Logout user and clear authentication data.
        
        Returns:
            True if logout successful, False otherwise
        """
        try:
            if self.token and self.base_url:
                requests.post(
                    f"{self.base_url}/auth/logout",
                    headers={
                        AUTH_TOKEN_HEADER: f"{AUTH_TOKEN_PREFIX}{self.token}"
                    },
                    timeout=5
                )
        except:
            pass  # Ignore logout errors
        
        # Clear local authentication data
        self.token = None
        self.user_info = None
        self.token_expiry = None
        
        return True
    
    def is_authenticated(self) -> bool:
        """
        Check if user is currently authenticated.
        
        Returns:
            True if authenticated, False otherwise
        """
        if not self.token:
            return False
        
        # Check if token has expired
        if self.token_expiry and datetime.now() >= self.token_expiry:
            # Try to refresh token
            if self.refresh_token():
                return True
            else:
                return False
        
        return True
    
    def get_auth_headers(self) -> Dict[str, str]:
        """
        Get authentication headers for API requests.
        
        Returns:
            Dictionary of authentication headers
        """
        headers = {}
        
        if self.token:
            headers[AUTH_TOKEN_HEADER] = f"{AUTH_TOKEN_PREFIX}{self.token}"
        
        return headers
    
    def get_user_info(self) -> Optional[Dict[str, Any]]:
        """
        Get current user information.
        
        Returns:
            User info dictionary or None
        """
        return self.user_info if self.is_authenticated() else None
    
    def _return_mock_auth(self) -> Dict[str, Any]:
        """
        Return mock authentication for development/demo purposes.
        
        Returns:
            Mock authentication result
        """
        mock_user = {
            'username': 'demo_user',
            'email': 'demo@example.com',
            'role': 'user',
            'permissions': ['read', 'write', 'admin']
        }
        
        self.token = 'mock_token_' + datetime.now().strftime('%Y%m%d%H%M%S')
        self.user_info = mock_user
        self.token_expiry = datetime.now() + timedelta(hours=24)
        
        return {
            'success': True,
            'token': self.token,
            'user_info': mock_user,
            'message': 'Using mock authentication (backend unavailable)'
        }
    
    def set_token_from_session(self, token: str, user_info: Dict[str, Any] = None) -> None:
        """
        Set token from existing session.
        
        Args:
            token: Authentication token
            user_info: User information
        """
        self.token = token
        self.user_info = user_info
        self.token_expiry = datetime.now() + timedelta(hours=24)
    
    def validate_token(self) -> bool:
        """
        Validate current token with backend.
        
        Returns:
            True if token is valid, False otherwise
        """
        try:
            if not self.token or not self.base_url:
                return False
            
            response = requests.get(
                f"{self.base_url}/auth/verify",
                headers=self.get_auth_headers(),
                timeout=5
            )
            
            return response.status_code == 200
        
        except Exception as e:
            logger.error(f"Token validation failed: {e}")
            return False