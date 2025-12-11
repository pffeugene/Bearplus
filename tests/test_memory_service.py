import pytest
from metadevdroid.memory.models.entities import TaskStatus, AgentRunStatus


def test_create_project(memory_service):
    """Test creating a project."""
    project = memory_service.create_project(
        name="Test Project",
        description="Test description"
    )
    
    assert project.id is not None
    assert project.name == "Test Project"
    assert project.description == "Test description"
    
    memory_service.vector_store.upsert_embedding.assert_called_once()


def test_get_project(memory_service):
    """Test getting a project."""
    project = memory_service.create_project(name="Test Project")
    
    retrieved = memory_service.get_project(project.id)
    assert retrieved is not None
    assert retrieved.id == project.id
    assert retrieved.name == project.name


def test_list_projects(memory_service):
    """Test listing projects."""
    memory_service.create_project(name="Project 1")
    memory_service.create_project(name="Project 2")
    
    projects = memory_service.list_projects()
    assert len(projects) == 2


def test_update_project(memory_service):
    """Test updating a project."""
    project = memory_service.create_project(name="Test Project")
    
    updated = memory_service.update_project(
        project.id,
        name="Updated Project",
        description="Updated description"
    )
    
    assert updated is not None
    assert updated.name == "Updated Project"
    assert updated.description == "Updated description"


def test_delete_project(memory_service):
    """Test deleting a project."""
    project = memory_service.create_project(name="Test Project")
    
    success = memory_service.delete_project(project.id)
    assert success is True
    
    retrieved = memory_service.get_project(project.id)
    assert retrieved is None


def test_create_requirement(memory_service):
    """Test creating a requirement."""
    project = memory_service.create_project(name="Test Project")
    
    requirement = memory_service.create_requirement(
        project_id=project.id,
        title="Test Requirement",
        description="Test description",
        priority=1
    )
    
    assert requirement.id is not None
    assert requirement.project_id == project.id
    assert requirement.title == "Test Requirement"
    assert requirement.priority == 1


def test_list_requirements(memory_service):
    """Test listing requirements."""
    project = memory_service.create_project(name="Test Project")
    
    memory_service.create_requirement(
        project_id=project.id,
        title="Requirement 1"
    )
    memory_service.create_requirement(
        project_id=project.id,
        title="Requirement 2"
    )
    
    requirements = memory_service.list_requirements(project_id=project.id)
    assert len(requirements) == 2


def test_create_task(memory_service):
    """Test creating a task."""
    project = memory_service.create_project(name="Test Project")
    requirement = memory_service.create_requirement(
        project_id=project.id,
        title="Test Requirement"
    )
    
    task = memory_service.create_task(
        project_id=project.id,
        title="Test Task",
        description="Test description",
        requirement_id=requirement.id
    )
    
    assert task.id is not None
    assert task.project_id == project.id
    assert task.requirement_id == requirement.id
    assert task.title == "Test Task"
    assert task.status == TaskStatus.PENDING


def test_update_task(memory_service):
    """Test updating a task."""
    project = memory_service.create_project(name="Test Project")
    task = memory_service.create_task(
        project_id=project.id,
        title="Test Task"
    )
    
    updated = memory_service.update_task(
        task.id,
        status=TaskStatus.COMPLETED
    )
    
    assert updated is not None
    assert updated.status == TaskStatus.COMPLETED
    assert updated.completed_at is not None


def test_list_tasks(memory_service):
    """Test listing tasks."""
    project = memory_service.create_project(name="Test Project")
    
    memory_service.create_task(project_id=project.id, title="Task 1")
    memory_service.create_task(project_id=project.id, title="Task 2")
    
    tasks = memory_service.list_tasks(project_id=project.id)
    assert len(tasks) == 2


def test_create_agent_run(memory_service):
    """Test creating an agent run."""
    project = memory_service.create_project(name="Test Project")
    task = memory_service.create_task(project_id=project.id, title="Test Task")
    
    agent_run = memory_service.create_agent_run(
        task_id=task.id,
        agent_name="TestAgent",
        input_data="test input"
    )
    
    assert agent_run.id is not None
    assert agent_run.task_id == task.id
    assert agent_run.agent_name == "TestAgent"
    assert agent_run.status == AgentRunStatus.STARTED


def test_update_agent_run(memory_service):
    """Test updating an agent run."""
    project = memory_service.create_project(name="Test Project")
    task = memory_service.create_task(project_id=project.id, title="Test Task")
    agent_run = memory_service.create_agent_run(
        task_id=task.id,
        agent_name="TestAgent"
    )
    
    updated = memory_service.update_agent_run(
        agent_run.id,
        status=AgentRunStatus.COMPLETED,
        output_data="test output"
    )
    
    assert updated is not None
    assert updated.status == AgentRunStatus.COMPLETED
    assert updated.output_data == "test output"
    assert updated.completed_at is not None


def test_search_similar(memory_service):
    """Test vector similarity search."""
    memory_service.vector_store.query.return_value = [
        {
            'id': 'project_1',
            'text': 'Test Project',
            'metadata': {'entity_type': 'project', 'entity_id': 1},
            'distance': 0.5
        }
    ]
    
    results = memory_service.search_similar("test query", entity_type="project")
    
    assert len(results) == 1
    assert results[0]['id'] == 'project_1'
    memory_service.vector_store.query.assert_called_once()


def test_cache_operations(memory_service):
    """Test cache operations."""
    key = "test_key"
    value = {"test": "data"}
    
    memory_service.set_cached(key, value)
    memory_service.cache.set.assert_called_once_with(key, value, None)
    
    memory_service.get_cached(key)
    memory_service.cache.get.assert_called_once_with(key)
    
    memory_service.invalidate_cache(key)
    memory_service.cache.delete.assert_called_once_with(key)


def test_memory_service_without_backends(memory_service_no_backends):
    """Test memory service works without vector store or cache."""
    project = memory_service_no_backends.create_project(name="Test Project")
    assert project.id is not None
    
    retrieved = memory_service_no_backends.get_project(project.id)
    assert retrieved is not None
    
    results = memory_service_no_backends.search_similar("test")
    assert results == []
    
    assert memory_service_no_backends.get_cached("key") is None
    assert memory_service_no_backends.set_cached("key", "value") is False
