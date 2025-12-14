"""Model tests."""
from datetime import datetime

from app.models import Project, AgentRun, Artifact, SystemSetting


def test_project_model():
    """Test Project model."""
    project = Project(
        name="Test Project",
        description="Test",
        status="draft",
        created_at=datetime.utcnow(),
        updated_at=datetime.utcnow(),
    )
    assert project.name == "Test Project"
    assert project.status == "draft"


def test_agent_run_model():
    """Test AgentRun model."""
    run = AgentRun(
        project_id=1,
        agent_type="agent_1",
        status="pending",
        created_at=datetime.utcnow(),
    )
    assert run.agent_type == "agent_1"
    assert run.status == "pending"


def test_artifact_model():
    """Test Artifact model."""
    artifact = Artifact(
        project_id=1,
        name="test.txt",
        artifact_type="output",
        content_path="/path/to/test.txt",
        created_at=datetime.utcnow(),
    )
    assert artifact.name == "test.txt"
    assert artifact.artifact_type == "output"


def test_system_setting_model():
    """Test SystemSetting model."""
    setting = SystemSetting(
        key="llm_model",
        value="gpt-3.5-turbo",
        category="llm",
        created_at=datetime.utcnow(),
        updated_at=datetime.utcnow(),
    )
    assert setting.key == "llm_model"
    assert setting.value == "gpt-3.5-turbo"
