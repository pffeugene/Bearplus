import pytest
from unittest.mock import patch, MagicMock
from metadevdroid.scripts.init_db import init_db, seed_data


@patch('metadevdroid.scripts.init_db.create_db_and_tables')
def test_init_db(mock_create_tables):
    """Test database initialization."""
    init_db()
    
    mock_create_tables.assert_called_once()


@patch('metadevdroid.scripts.init_db.get_session')
@patch('metadevdroid.scripts.init_db.create_memory_service')
def test_seed_data(mock_create_service, mock_get_session):
    """Test database seeding."""
    mock_session = MagicMock()
    mock_get_session.return_value = iter([mock_session])
    
    mock_service = MagicMock()
    mock_create_service.return_value = mock_service
    
    mock_project = MagicMock()
    mock_project.id = 1
    mock_project.name = "Sample Project"
    mock_service.create_project.return_value = mock_project
    
    mock_requirement = MagicMock()
    mock_requirement.id = 1
    mock_requirement.title = "Sample Requirement"
    mock_service.create_requirement.return_value = mock_requirement
    
    mock_task = MagicMock()
    mock_task.id = 1
    mock_task.title = "Sample Task"
    mock_service.create_task.return_value = mock_task
    
    seed_data()
    
    mock_service.create_project.assert_called_once()
    mock_service.create_requirement.assert_called_once()
    mock_service.create_task.assert_called_once()
