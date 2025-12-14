import pytest
from fastapi.testclient import TestClient
from unittest.mock import AsyncMock, MagicMock, patch
from src.api.app import app
from src.orchestrator.orchestrator import Orchestrator


client = TestClient(app)


def test_health_endpoint():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "healthy"


def test_root_endpoint():
    response = client.get("/")
    assert response.status_code == 200
    assert "service" in response.json()
    assert "endpoints" in response.json()


def test_metrics_endpoint():
    response = client.get("/metrics")
    assert response.status_code == 200
    assert b"ui_designer_requests_total" in response.content


@patch("src.api.routes.agents.Orchestrator")
def test_run_ui_designer_success(mock_orchestrator_class, sample_input_data, sample_output_data):
    mock_orchestrator = MagicMock()
    mock_orchestrator.invoke_agent = AsyncMock(return_value={
        "task_id": "test-task-id",
        "status": "completed",
        "output": sample_output_data
    })
    mock_orchestrator.get_task_status = MagicMock(return_value={
        "task_id": "test-task-id",
        "status": "completed",
        "created_at": "2024-01-01T00:00:00",
        "completed_at": "2024-01-01T00:00:10",
        "output": sample_output_data
    })
    mock_shared_memory = MagicMock()
    mock_shared_memory.get_task_by_idempotency_token = MagicMock(return_value=None)
    mock_orchestrator.shared_memory = mock_shared_memory
    mock_orchestrator_class.return_value = mock_orchestrator
    
    request_data = {
        "input": sample_input_data
    }
    
    response = client.post("/agents/ui-designer/run", json=request_data)
    
    assert response.status_code == 202
    data = response.json()
    assert data["status"] == "completed"
    assert "task_id" in data


@patch("src.api.routes.agents.Orchestrator")
def test_run_ui_designer_with_idempotency_token(mock_orchestrator_class, sample_input_data):
    mock_orchestrator = MagicMock()
    mock_shared_memory = MagicMock()
    mock_shared_memory.get_task_by_idempotency_token = MagicMock(return_value="existing-task-id")
    mock_orchestrator.shared_memory = mock_shared_memory
    mock_orchestrator.get_task_status = MagicMock(return_value={
        "task_id": "existing-task-id",
        "status": "completed",
        "created_at": "2024-01-01T00:00:00",
        "completed_at": "2024-01-01T00:00:10",
        "output": {}
    })
    mock_orchestrator_class.return_value = mock_orchestrator
    
    request_data = {
        "input": sample_input_data,
        "idempotency_token": "test-token-123"
    }
    
    response = client.post("/agents/ui-designer/run", json=request_data)
    
    assert response.status_code == 202
    data = response.json()
    assert data["task_id"] == "existing-task-id"


@patch("src.api.routes.agents.Orchestrator")
def test_get_ui_designer_task_success(mock_orchestrator_class, sample_output_data):
    mock_orchestrator = MagicMock()
    mock_orchestrator.get_task_status = MagicMock(return_value={
        "task_id": "test-task-id",
        "status": "completed",
        "created_at": "2024-01-01T00:00:00",
        "completed_at": "2024-01-01T00:00:10",
        "output": sample_output_data
    })
    mock_orchestrator_class.return_value = mock_orchestrator
    
    response = client.get("/agents/ui-designer/test-task-id")
    
    assert response.status_code == 200
    data = response.json()
    assert data["task_id"] == "test-task-id"
    assert data["status"] == "completed"


@patch("src.api.routes.agents.Orchestrator")
def test_get_ui_designer_task_not_found(mock_orchestrator_class):
    mock_orchestrator = MagicMock()
    mock_orchestrator.get_task_status = MagicMock(return_value=None)
    mock_orchestrator_class.return_value = mock_orchestrator
    
    response = client.get("/agents/ui-designer/nonexistent-task-id")
    
    assert response.status_code == 404
    assert "not found" in response.json()["detail"]


@patch("src.api.routes.agents.Orchestrator")
def test_get_agent_registry(mock_orchestrator_class):
    mock_orchestrator = MagicMock()
    mock_orchestrator.list_available_agents = MagicMock(return_value={
        "ui_designer": {
            "description": "UI Designer Agent",
            "version": "1.0.0"
        }
    })
    mock_orchestrator_class.return_value = mock_orchestrator
    
    response = client.get("/agents/registry")
    
    assert response.status_code == 200
    data = response.json()
    assert "ui_designer" in data


def test_validation_error_handling():
    request_data = {
        "input": {
            "invalid_field": "value"
        }
    }
    
    response = client.post("/agents/ui-designer/run", json=request_data)
    
    assert response.status_code == 422
    assert "error" in response.json()


@patch("src.api.routes.agents.Orchestrator")
def test_run_ui_designer_with_fallback(mock_orchestrator_class, sample_input_data):
    fallback_output = {
        "colors": [],
        "layout_hierarchy": [],
        "components": [],
        "metadata": {"source": "fallback_template"}
    }
    
    mock_orchestrator = MagicMock()
    mock_orchestrator.invoke_agent = AsyncMock(return_value={
        "task_id": "test-task-id",
        "status": "completed",
        "output": fallback_output
    })
    mock_orchestrator.get_task_status = MagicMock(return_value={
        "task_id": "test-task-id",
        "status": "completed",
        "created_at": "2024-01-01T00:00:00",
        "completed_at": "2024-01-01T00:00:10",
        "output": fallback_output
    })
    mock_shared_memory = MagicMock()
    mock_shared_memory.get_task_by_idempotency_token = MagicMock(return_value=None)
    mock_orchestrator.shared_memory = mock_shared_memory
    mock_orchestrator_class.return_value = mock_orchestrator
    
    request_data = {
        "input": sample_input_data
    }
    
    response = client.post("/agents/ui-designer/run", json=request_data)
    
    assert response.status_code == 202
    data = response.json()
    assert data["used_fallback"] is True
