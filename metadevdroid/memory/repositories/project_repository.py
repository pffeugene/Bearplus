from typing import Optional, List
from sqlmodel import Session, select
from metadevdroid.memory.models.entities import Project, Requirement, Task
from metadevdroid.memory.repositories.base import BaseRepository


class ProjectRepository(BaseRepository[Project]):
    """Repository for Project entities."""
    
    def __init__(self, session: Session):
        super().__init__(session, Project)
    
    def get_by_name(self, name: str) -> Optional[Project]:
        """Get a project by name."""
        statement = select(Project).where(Project.name == name)
        result = self.session.exec(statement).first()
        return result
    
    def get_requirements(self, project_id: int) -> List[Requirement]:
        """Get all requirements for a project."""
        statement = select(Requirement).where(Requirement.project_id == project_id)
        results = self.session.exec(statement)
        return list(results.all())
    
    def get_tasks(self, project_id: int) -> List[Task]:
        """Get all tasks for a project."""
        statement = select(Task).where(Task.project_id == project_id)
        results = self.session.exec(statement)
        return list(results.all())
