"""Error handling tests."""
from fastapi import status

from app.errors import (
    APIError,
    ResourceNotFoundError,
    ValidationError,
    UnauthorizedError,
    ForbiddenError,
    ConflictError,
)


def test_api_error():
    """Test APIError."""
    error = APIError(
        code="TEST_ERROR",
        message="Test error message",
        status_code=status.HTTP_400_BAD_REQUEST,
    )
    assert error.code == "TEST_ERROR"
    assert error.message == "Test error message"
    assert error.status_code == 400


def test_resource_not_found_error():
    """Test ResourceNotFoundError."""
    error = ResourceNotFoundError("Project", 123)
    assert error.code == "RESOURCE_NOT_FOUND"
    assert "not found" in error.message.lower()


def test_validation_error():
    """Test ValidationError."""
    error = ValidationError("Invalid input", {"field": "name"})
    assert error.code == "VALIDATION_ERROR"
    assert error.status_code == 422


def test_unauthorized_error():
    """Test UnauthorizedError."""
    error = UnauthorizedError()
    assert error.code == "UNAUTHORIZED"
    assert error.status_code == 401


def test_forbidden_error():
    """Test ForbiddenError."""
    error = ForbiddenError()
    assert error.code == "FORBIDDEN"
    assert error.status_code == 403


def test_conflict_error():
    """Test ConflictError."""
    error = ConflictError("Already exists")
    assert error.code == "CONFLICT"
    assert error.status_code == 409
