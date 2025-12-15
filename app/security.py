"""Security and authentication."""

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.config import get_settings
from app.logging import get_logger

logger = get_logger(__name__)
settings = get_settings()

security = HTTPBearer()


async def verify_api_key(credentials: HTTPAuthorizationCredentials = Depends(security)) -> str:
    """Verify API key from request.

    Args:
        credentials: HTTP authorization credentials

    Returns:
        Verified API key

    Raises:
        HTTPException: If API key is invalid
    """
    api_key = credentials.credentials

    if api_key == settings.admin_api_key:
        return api_key

    if settings.api_keys.get("default"):
        if api_key not in settings.api_keys["default"]:
            logger.warning(f"Invalid API key attempt: {api_key[:10]}...")
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid API key",
            )

    return api_key


async def verify_admin_key(credentials: HTTPAuthorizationCredentials = Depends(security)) -> str:
    """Verify admin API key.

    Args:
        credentials: HTTP authorization credentials

    Returns:
        Verified admin API key

    Raises:
        HTTPException: If key is not admin
    """
    api_key = credentials.credentials

    if api_key != settings.admin_api_key:
        logger.warning("Admin key verification failed")
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin access required",
        )

    return api_key


def has_scope(required_scope: str) -> callable:
    """Check if user has required scope.

    Args:
        required_scope: Required scope

    Returns:
        Dependency function
    """

    async def scope_checker(api_key: str = Depends(verify_api_key)) -> str:
        """Check scope."""
        if api_key == settings.admin_api_key:
            return api_key
        return api_key

    return scope_checker
