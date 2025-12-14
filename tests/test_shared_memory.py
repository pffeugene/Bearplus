import pytest
from src.shared_memory.storage import SharedMemory


def test_shared_memory_initialization(temp_storage_path):
    sm = SharedMemory(storage_path=temp_storage_path)
    
    assert sm.storage_path.exists()
    assert sm.ui_artifacts_path.exists()
    assert sm.tasks_path.exists()


def test_store_and_get_ui_artifact(shared_memory):
    task_id = "test-task-123"
    artifact = {
        "colors": [{"name": "primary", "hex": "#FF0000"}],
        "layout_hierarchy": [],
        "components": []
    }
    
    shared_memory.store_ui_artifact(task_id, artifact)
    
    retrieved = shared_memory.get_ui_artifact(task_id)
    
    assert retrieved == artifact


def test_get_nonexistent_ui_artifact(shared_memory):
    result = shared_memory.get_ui_artifact("nonexistent-task")
    
    assert result is None


def test_store_and_get_task(shared_memory):
    task_id = "test-task-456"
    task_data = {
        "task_id": task_id,
        "status": "completed",
        "created_at": "2024-01-01T00:00:00"
    }
    
    shared_memory.store_task(task_id, task_data)
    
    retrieved = shared_memory.get_task(task_id)
    
    assert retrieved["task_id"] == task_id
    assert retrieved["status"] == "completed"
    assert "updated_at" in retrieved


def test_get_nonexistent_task(shared_memory):
    result = shared_memory.get_task("nonexistent-task")
    
    assert result is None


def test_idempotency_token(shared_memory):
    token = "token-123"
    task_id = "task-789"
    
    shared_memory.store_idempotency_token(token, task_id)
    
    retrieved_task_id = shared_memory.get_task_by_idempotency_token(token)
    
    assert retrieved_task_id == task_id


def test_get_nonexistent_idempotency_token(shared_memory):
    result = shared_memory.get_task_by_idempotency_token("nonexistent-token")
    
    assert result is None


def test_shared_memory_is_available(shared_memory):
    assert shared_memory.is_available() is True


def test_shared_memory_unavailable_when_path_invalid(temp_storage_path):
    from unittest.mock import patch, MagicMock
    
    sm = SharedMemory(storage_path=temp_storage_path)
    
    with patch('pathlib.Path.touch', side_effect=PermissionError("Permission denied")):
        available = sm.is_available()
    
    assert available is False
