from datetime import datetime, timezone
from typing import Optional
from enum import Enum
from sqlmodel import Field, SQLModel, Relationship


def utc_now():
    return datetime.now(timezone.utc)


class TaskStatus(str, Enum):
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    FAILED = "failed"


class AgentRunStatus(str, Enum):
    STARTED = "started"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"


class Project(SQLModel, table=True):
    __tablename__ = "projects"
    
    id: Optional[int] = Field(default=None, primary_key=True)
    name: str = Field(index=True)
    description: Optional[str] = None
    created_at: datetime = Field(default_factory=utc_now)
    updated_at: datetime = Field(default_factory=utc_now)
    
    requirements: list["Requirement"] = Relationship(back_populates="project")
    tasks: list["Task"] = Relationship(back_populates="project")


class Requirement(SQLModel, table=True):
    __tablename__ = "requirements"
    
    id: Optional[int] = Field(default=None, primary_key=True)
    project_id: int = Field(foreign_key="projects.id", index=True)
    title: str
    description: Optional[str] = None
    priority: int = Field(default=0)
    created_at: datetime = Field(default_factory=utc_now)
    updated_at: datetime = Field(default_factory=utc_now)
    
    project: Optional[Project] = Relationship(back_populates="requirements")
    tasks: list["Task"] = Relationship(back_populates="requirement")


class Task(SQLModel, table=True):
    __tablename__ = "tasks"
    
    id: Optional[int] = Field(default=None, primary_key=True)
    project_id: int = Field(foreign_key="projects.id", index=True)
    requirement_id: Optional[int] = Field(
        default=None, 
        foreign_key="requirements.id", 
        index=True
    )
    title: str
    description: Optional[str] = None
    status: TaskStatus = Field(default=TaskStatus.PENDING)
    created_at: datetime = Field(default_factory=utc_now)
    updated_at: datetime = Field(default_factory=utc_now)
    completed_at: Optional[datetime] = None
    
    project: Optional[Project] = Relationship(back_populates="tasks")
    requirement: Optional[Requirement] = Relationship(back_populates="tasks")
    agent_runs: list["AgentRun"] = Relationship(back_populates="task")


class AgentRun(SQLModel, table=True):
    __tablename__ = "agent_runs"
    
    id: Optional[int] = Field(default=None, primary_key=True)
    task_id: int = Field(foreign_key="tasks.id", index=True)
    agent_name: str
    status: AgentRunStatus = Field(default=AgentRunStatus.STARTED)
    input_data: Optional[str] = None
    output_data: Optional[str] = None
    error_message: Optional[str] = None
    started_at: datetime = Field(default_factory=utc_now)
    completed_at: Optional[datetime] = None
    
    task: Optional[Task] = Relationship(back_populates="agent_runs")


class Embedding(SQLModel, table=True):
    __tablename__ = "embeddings"
    
    id: Optional[int] = Field(default=None, primary_key=True)
    entity_type: str = Field(index=True)
    entity_id: int = Field(index=True)
    text_content: str
    vector_id: Optional[str] = None
    created_at: datetime = Field(default_factory=utc_now)
