"""Error handling and custom exceptions."""
from typing import Any, Optional

from fastapi import HTTPException, status


class APIError(HTTPException):
    """Base API error with v2.0 semantics."""

    def __init__(
        self,
        code: str,
        message: str,
        status_code: int = status.HTTP_400_BAD_REQUEST,
        details: Optional[dict[str, Any]] = None,
    ):
        """Initialize API error."""
        self.code = code
        self.message = message
        self.details = details or {}
        super().__init__(status_code=status_code, detail=message)


class ResourceNotFoundError(APIError):
    """Resource not found error."""

    def __init__(self, resource: str, resource_id: Any):
        """Initialize not found error."""
        super().__init__(
            code="RESOURCE_NOT_FOUND",
            message=f"{resource} with id {resource_id} not found",
            status_code=status.HTTP_404_NOT_FOUND,
            details={"resource": resource, "resource_id": resource_id},
        )


class ValidationError(APIError):
    """Validation error."""

    def __init__(self, message: str, details: Optional[dict[str, Any]] = None):
        """Initialize validation error."""
        super().__init__(
            code="VALIDATION_ERROR",
            message=message,
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            details=details,
        )


class UnauthorizedError(APIError):
    """Unauthorized error."""

    def __init__(self, message: str = "Unauthorized"):
        """Initialize unauthorized error."""
        super().__init__(
            code="UNAUTHORIZED",
            message=message,
            status_code=status.HTTP_401_UNAUTHORIZED,
        )


class ForbiddenError(APIError):
    """Forbidden error."""

    def __init__(self, message: str = "Forbidden"):
        """Initialize forbidden error."""
        super().__init__(
            code="FORBIDDEN",
            message=message,
            status_code=status.HTTP_403_FORBIDDEN,
        )


class ConflictError(APIError):
    """Conflict error."""

    def __init__(self, message: str, details: Optional[dict[str, Any]] = None):
        """Initialize conflict error."""
        super().__init__(
            code="CONFLICT",
            message=message,
            status_code=status.HTTP_409_CONFLICT,
            details=details,
        )


class InternalServerError(APIError):
    """Internal server error."""

    def __init__(self, message: str = "Internal server error"):
        """Initialize internal server error."""
        super().__init__(
            code="INTERNAL_SERVER_ERROR",
            message=message,
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        )
