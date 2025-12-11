from typing import Optional, List
from sqlmodel import Session, select
from metadevdroid.memory.models.entities import Task, TaskStatus
from metadevdroid.memory.repositories.base import BaseRepository


class TaskRepository(BaseRepository[Task]):
    """Repository for Task entities."""
    
    def __init__(self, session: Session):
        super().__init__(session, Task)
    
    def list_by_project(self, project_id: int) -> List[Task]:
        """List tasks by project."""
        statement = select(Task).where(Task.project_id == project_id)
        results = self.session.exec(statement)
        return list(results.all())
    
    def list_by_requirement(self, requirement_id: int) -> List[Task]:
        """List tasks by requirement."""
        statement = select(Task).where(Task.requirement_id == requirement_id)
        results = self.session.exec(statement)
        return list(results.all())
    
    def list_by_status(self, status: TaskStatus) -> List[Task]:
        """List tasks by status."""
        statement = select(Task).where(Task.status == status)
        results = self.session.exec(statement)
        return list(results.all())
