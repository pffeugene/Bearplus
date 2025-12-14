"""Schema tests."""
from datetime import datetime

from app.schemas import (
    ProjectCreate,
    ProjectResponse,
    ErrorResponse,
)


def test_project_create_schema():
    """Test ProjectCreate schema."""
    data = {
        "name": "Test Project",
        "description": "A test project",
    }
    project = ProjectCreate(**data)
    assert project.name == "Test Project"
    assert project.description == "A test project"


def test_project_response_schema():
    """Test ProjectResponse schema."""
    data = {
        "id": 1,
        "name": "Test Project",
        "description": "A test project",
        "status": "draft",
        "created_at": datetime.utcnow(),
        "updated_at": datetime.utcnow(),
        "created_by": None,
    }
    project = ProjectResponse(**data)
    assert project.id == 1
    assert project.name == "Test Project"


def test_error_response_schema():
    """Test ErrorResponse schema."""
    data = {
        "code": "RESOURCE_NOT_FOUND",
        "message": "Resource not found",
        "details": {"resource": "Project", "resource_id": 1},
        "timestamp": datetime.utcnow(),
    }
    error = ErrorResponse(**data)
    assert error.code == "RESOURCE_NOT_FOUND"
    assert error.message == "Resource not found"
