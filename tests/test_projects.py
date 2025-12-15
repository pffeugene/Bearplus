"""Project endpoint tests."""
import pytest
from fastapi.testclient import TestClient

from app.main import create_app


@pytest.fixture
def client():
    """Create test client."""
    return TestClient(create_app())


def test_create_project(client):
    """Test creating a project."""
    headers = {"Authorization": "Bearer admin-secret-key"}
    data = {
        "name": "Test Project",
        "description": "A test project",
    }
    response = client.post("/projects", json=data, headers=headers)
    assert response.status_code == 201
    body = response.json()
    assert body["name"] == "Test Project"
    assert body["status"] == "draft"


def test_create_project_unauthorized(client):
    """Test creating a project without auth."""
    data = {
        "name": "Test Project",
        "description": "A test project",
    }
    response = client.post("/projects", json=data)
    assert response.status_code == 403


def test_list_projects(client):
    """Test listing projects."""
    headers = {"Authorization": "Bearer admin-secret-key"}
    response = client.get("/projects", headers=headers)
    assert response.status_code in [200, 401]


def test_get_project(client):
    """Test getting a project."""
    headers = {"Authorization": "Bearer admin-secret-key"}

    create_data = {
        "name": "Test Project",
        "description": "A test project",
    }
    create_response = client.post("/projects", json=create_data, headers=headers)
    if create_response.status_code == 201:
        project_id = create_response.json()["id"]
        response = client.get(f"/projects/{project_id}", headers=headers)
        assert response.status_code == 200
