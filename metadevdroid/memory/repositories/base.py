from typing import TypeVar, Generic, Optional, List, Type
from sqlmodel import Session, SQLModel, select
from datetime import datetime, timezone

T = TypeVar("T", bound=SQLModel)


class BaseRepository(Generic[T]):
    """Base repository with common CRUD operations."""
    
    def __init__(self, session: Session, model: Type[T]):
        self.session = session
        self.model = model
    
    def create(self, entity: T) -> T:
        """Create a new entity."""
        self.session.add(entity)
        self.session.commit()
        self.session.refresh(entity)
        return entity
    
    def get(self, entity_id: int) -> Optional[T]:
        """Get an entity by ID."""
        return self.session.get(self.model, entity_id)
    
    def list_all(self) -> List[T]:
        """List all entities."""
        statement = select(self.model)
        results = self.session.exec(statement)
        return list(results.all())
    
    def update(self, entity_id: int, **kwargs) -> Optional[T]:
        """Update an entity."""
        entity = self.get(entity_id)
        if not entity:
            return None
        
        for key, value in kwargs.items():
            if hasattr(entity, key):
                setattr(entity, key, value)
        
        if hasattr(entity, 'updated_at'):
            entity.updated_at = datetime.now(timezone.utc)
        
        self.session.add(entity)
        self.session.commit()
        self.session.refresh(entity)
        return entity
    
    def delete(self, entity_id: int) -> bool:
        """Delete an entity."""
        entity = self.get(entity_id)
        if not entity:
            return False
        
        self.session.delete(entity)
        self.session.commit()
        return True
