import pytest
from metadevdroid.memory.models.entities import (
    Project, Requirement, Task, AgentRun, TaskStatus, AgentRunStatus
)
from metadevdroid.memory.repositories.project_repository import ProjectRepository
from metadevdroid.memory.repositories.requirement_repository import RequirementRepository
from metadevdroid.memory.repositories.task_repository import TaskRepository
from metadevdroid.memory.repositories.agent_run_repository import AgentRunRepository


def test_project_repository_crud(session):
    """Test Project repository CRUD operations."""
    repo = ProjectRepository(session)
    
    project = Project(name="Test Project", description="Test description")
    created = repo.create(project)
    
    assert created.id is not None
    assert created.name == "Test Project"
    
    retrieved = repo.get(created.id)
    assert retrieved is not None
    assert retrieved.id == created.id
    
    updated = repo.update(created.id, name="Updated Project")
    assert updated.name == "Updated Project"
    
    all_projects = repo.list_all()
    assert len(all_projects) == 1
    
    deleted = repo.delete(created.id)
    assert deleted is True
    
    assert repo.get(created.id) is None


def test_project_repository_get_by_name(session):
    """Test getting a project by name."""
    repo = ProjectRepository(session)
    
    project = Project(name="Unique Project")
    repo.create(project)
    
    retrieved = repo.get_by_name("Unique Project")
    assert retrieved is not None
    assert retrieved.name == "Unique Project"


def test_requirement_repository_crud(session):
    """Test Requirement repository CRUD operations."""
    proj_repo = ProjectRepository(session)
    req_repo = RequirementRepository(session)
    
    project = proj_repo.create(Project(name="Test Project"))
    
    requirement = Requirement(
        project_id=project.id,
        title="Test Requirement",
        priority=1
    )
    created = req_repo.create(requirement)
    
    assert created.id is not None
    assert created.project_id == project.id
    
    retrieved = req_repo.get(created.id)
    assert retrieved is not None
    
    requirements = req_repo.list_by_project(project.id)
    assert len(requirements) == 1


def test_requirement_repository_list_by_priority(session):
    """Test listing requirements by priority."""
    proj_repo = ProjectRepository(session)
    req_repo = RequirementRepository(session)
    
    project = proj_repo.create(Project(name="Test Project"))
    
    req_repo.create(Requirement(project_id=project.id, title="Low Priority", priority=1))
    req_repo.create(Requirement(project_id=project.id, title="High Priority", priority=5))
    
    high_priority = req_repo.list_by_priority(min_priority=3)
    assert len(high_priority) == 1
    assert high_priority[0].priority == 5


def test_task_repository_crud(session):
    """Test Task repository CRUD operations."""
    proj_repo = ProjectRepository(session)
    task_repo = TaskRepository(session)
    
    project = proj_repo.create(Project(name="Test Project"))
    
    task = Task(project_id=project.id, title="Test Task")
    created = task_repo.create(task)
    
    assert created.id is not None
    assert created.status == TaskStatus.PENDING
    
    updated = task_repo.update(created.id, status=TaskStatus.COMPLETED)
    assert updated.status == TaskStatus.COMPLETED
    
    tasks = task_repo.list_by_project(project.id)
    assert len(tasks) == 1


def test_task_repository_list_by_status(session):
    """Test listing tasks by status."""
    proj_repo = ProjectRepository(session)
    task_repo = TaskRepository(session)
    
    project = proj_repo.create(Project(name="Test Project"))
    
    task_repo.create(Task(project_id=project.id, title="Task 1", status=TaskStatus.PENDING))
    task_repo.create(Task(project_id=project.id, title="Task 2", status=TaskStatus.COMPLETED))
    
    pending_tasks = task_repo.list_by_status(TaskStatus.PENDING)
    assert len(pending_tasks) == 1
    assert pending_tasks[0].status == TaskStatus.PENDING


def test_agent_run_repository_crud(session):
    """Test AgentRun repository CRUD operations."""
    proj_repo = ProjectRepository(session)
    task_repo = TaskRepository(session)
    run_repo = AgentRunRepository(session)
    
    project = proj_repo.create(Project(name="Test Project"))
    task = task_repo.create(Task(project_id=project.id, title="Test Task"))
    
    agent_run = AgentRun(task_id=task.id, agent_name="TestAgent")
    created = run_repo.create(agent_run)
    
    assert created.id is not None
    assert created.agent_name == "TestAgent"
    
    runs = run_repo.list_by_task(task.id)
    assert len(runs) == 1


def test_agent_run_repository_list_by_agent(session):
    """Test listing agent runs by agent name."""
    proj_repo = ProjectRepository(session)
    task_repo = TaskRepository(session)
    run_repo = AgentRunRepository(session)
    
    project = proj_repo.create(Project(name="Test Project"))
    task = task_repo.create(Task(project_id=project.id, title="Test Task"))
    
    run_repo.create(AgentRun(task_id=task.id, agent_name="Agent1"))
    run_repo.create(AgentRun(task_id=task.id, agent_name="Agent2"))
    run_repo.create(AgentRun(task_id=task.id, agent_name="Agent1"))
    
    agent1_runs = run_repo.list_by_agent("Agent1")
    assert len(agent1_runs) == 2
