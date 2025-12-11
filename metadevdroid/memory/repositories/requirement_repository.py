from typing import Optional, List
from sqlmodel import Session, select
from metadevdroid.memory.models.entities import Requirement
from metadevdroid.memory.repositories.base import BaseRepository


class RequirementRepository(BaseRepository[Requirement]):
    """Repository for Requirement entities."""
    
    def __init__(self, session: Session):
        super().__init__(session, Requirement)
    
    def list_by_project(self, project_id: int) -> List[Requirement]:
        """List requirements by project."""
        statement = select(Requirement).where(Requirement.project_id == project_id)
        results = self.session.exec(statement)
        return list(results.all())
    
    def list_by_priority(self, min_priority: int = 0) -> List[Requirement]:
        """List requirements by minimum priority."""
        statement = select(Requirement).where(Requirement.priority >= min_priority).order_by(Requirement.priority.desc())
        results = self.session.exec(statement)
        return list(results.all())
