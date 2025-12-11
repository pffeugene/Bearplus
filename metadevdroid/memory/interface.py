from abc import ABC, abstractmethod
from typing import Optional, List, Dict, Any
from metadevdroid.memory.models.entities import (
    Project, Requirement, Task, AgentRun
)


class SharedMemory(ABC):
    """Abstract interface for shared memory operations."""
    
    @abstractmethod
    def create_project(self, name: str, description: Optional[str] = None) -> Project:
        """Create a new project."""
        pass
    
    @abstractmethod
    def get_project(self, project_id: int) -> Optional[Project]:
        """Get a project by ID."""
        pass
    
    @abstractmethod
    def list_projects(self) -> List[Project]:
        """List all projects."""
        pass
    
    @abstractmethod
    def update_project(self, project_id: int, **kwargs) -> Optional[Project]:
        """Update a project."""
        pass
    
    @abstractmethod
    def delete_project(self, project_id: int) -> bool:
        """Delete a project."""
        pass
    
    @abstractmethod
    def create_requirement(
        self, 
        project_id: int, 
        title: str, 
        description: Optional[str] = None,
        priority: int = 0
    ) -> Requirement:
        """Create a new requirement."""
        pass
    
    @abstractmethod
    def get_requirement(self, requirement_id: int) -> Optional[Requirement]:
        """Get a requirement by ID."""
        pass
    
    @abstractmethod
    def list_requirements(self, project_id: Optional[int] = None) -> List[Requirement]:
        """List requirements, optionally filtered by project."""
        pass
    
    @abstractmethod
    def create_task(
        self,
        project_id: int,
        title: str,
        description: Optional[str] = None,
        requirement_id: Optional[int] = None
    ) -> Task:
        """Create a new task."""
        pass
    
    @abstractmethod
    def get_task(self, task_id: int) -> Optional[Task]:
        """Get a task by ID."""
        pass
    
    @abstractmethod
    def list_tasks(
        self, 
        project_id: Optional[int] = None,
        requirement_id: Optional[int] = None
    ) -> List[Task]:
        """List tasks, optionally filtered by project or requirement."""
        pass
    
    @abstractmethod
    def update_task(self, task_id: int, **kwargs) -> Optional[Task]:
        """Update a task."""
        pass
    
    @abstractmethod
    def create_agent_run(
        self,
        task_id: int,
        agent_name: str,
        input_data: Optional[str] = None
    ) -> AgentRun:
        """Create a new agent run."""
        pass
    
    @abstractmethod
    def get_agent_run(self, run_id: int) -> Optional[AgentRun]:
        """Get an agent run by ID."""
        pass
    
    @abstractmethod
    def update_agent_run(self, run_id: int, **kwargs) -> Optional[AgentRun]:
        """Update an agent run."""
        pass
    
    @abstractmethod
    def search_similar(
        self, 
        query: str, 
        entity_type: Optional[str] = None,
        limit: int = 10
    ) -> List[Dict[str, Any]]:
        """Search for similar entities using vector similarity."""
        pass
    
    @abstractmethod
    def invalidate_cache(self, key: str) -> bool:
        """Invalidate a cache entry."""
        pass
    
    @abstractmethod
    def get_cached(self, key: str) -> Optional[Any]:
        """Get a cached value."""
        pass
    
    @abstractmethod
    def set_cached(self, key: str, value: Any, ttl: Optional[int] = None) -> bool:
        """Set a cached value."""
        pass
