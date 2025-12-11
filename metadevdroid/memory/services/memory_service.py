from typing import Optional, List, Dict, Any
from datetime import datetime, timezone
from sqlmodel import Session

from metadevdroid.memory.interface import SharedMemory
from metadevdroid.memory.models.entities import (
    Project, Requirement, Task, AgentRun, TaskStatus, AgentRunStatus
)
from metadevdroid.memory.repositories.project_repository import ProjectRepository
from metadevdroid.memory.repositories.requirement_repository import RequirementRepository
from metadevdroid.memory.repositories.task_repository import TaskRepository
from metadevdroid.memory.repositories.agent_run_repository import AgentRunRepository
from metadevdroid.memory.backends.vector_store import VectorStore
from metadevdroid.memory.backends.cache import CacheBackend


class MemoryService(SharedMemory):
    """Concrete implementation of SharedMemory interface."""
    
    def __init__(
        self,
        session: Session,
        vector_store: Optional[VectorStore] = None,
        cache: Optional[CacheBackend] = None
    ):
        self.session = session
        self.vector_store = vector_store
        self.cache = cache
        
        self.project_repo = ProjectRepository(session)
        self.requirement_repo = RequirementRepository(session)
        self.task_repo = TaskRepository(session)
        self.agent_run_repo = AgentRunRepository(session)
    
    def create_project(self, name: str, description: Optional[str] = None) -> Project:
        """Create a new project."""
        project = Project(name=name, description=description)
        project = self.project_repo.create(project)
        
        if self.vector_store and self.vector_store.is_available():
            text = f"{name} {description or ''}"
            self.vector_store.upsert_embedding(
                entity_id=f"project_{project.id}",
                text=text,
                metadata={"entity_type": "project", "entity_id": project.id}
            )
        
        self._invalidate_cache_pattern("projects:*")
        return project
    
    def get_project(self, project_id: int) -> Optional[Project]:
        """Get a project by ID."""
        cache_key = f"project:{project_id}"
        
        if self.cache and self.cache.is_available():
            cached = self.cache.get(cache_key)
            if cached:
                return Project(**cached)
        
        project = self.project_repo.get(project_id)
        
        if project and self.cache and self.cache.is_available():
            self.cache.set(cache_key, project.model_dump())
        
        return project
    
    def list_projects(self) -> List[Project]:
        """List all projects."""
        cache_key = "projects:all"
        
        if self.cache and self.cache.is_available():
            cached = self.cache.get(cache_key)
            if cached:
                return [Project(**p) for p in cached]
        
        projects = self.project_repo.list_all()
        
        if self.cache and self.cache.is_available():
            self.cache.set(cache_key, [p.model_dump() for p in projects])
        
        return projects
    
    def update_project(self, project_id: int, **kwargs) -> Optional[Project]:
        """Update a project."""
        project = self.project_repo.update(project_id, **kwargs)
        
        if project:
            if self.vector_store and self.vector_store.is_available():
                text = f"{project.name} {project.description or ''}"
                self.vector_store.upsert_embedding(
                    entity_id=f"project_{project.id}",
                    text=text,
                    metadata={"entity_type": "project", "entity_id": project.id}
                )
            
            self._invalidate_cache_pattern("projects:*")
            self._invalidate_cache(f"project:{project_id}")
        
        return project
    
    def delete_project(self, project_id: int) -> bool:
        """Delete a project."""
        success = self.project_repo.delete(project_id)
        
        if success:
            if self.vector_store and self.vector_store.is_available():
                self.vector_store.delete(f"project_{project_id}")
            
            self._invalidate_cache_pattern("projects:*")
            self._invalidate_cache(f"project:{project_id}")
        
        return success
    
    def create_requirement(
        self,
        project_id: int,
        title: str,
        description: Optional[str] = None,
        priority: int = 0
    ) -> Requirement:
        """Create a new requirement."""
        requirement = Requirement(
            project_id=project_id,
            title=title,
            description=description,
            priority=priority
        )
        requirement = self.requirement_repo.create(requirement)
        
        if self.vector_store and self.vector_store.is_available():
            text = f"{title} {description or ''}"
            self.vector_store.upsert_embedding(
                entity_id=f"requirement_{requirement.id}",
                text=text,
                metadata={
                    "entity_type": "requirement",
                    "entity_id": requirement.id,
                    "project_id": project_id
                }
            )
        
        self._invalidate_cache_pattern(f"requirements:project:{project_id}:*")
        return requirement
    
    def get_requirement(self, requirement_id: int) -> Optional[Requirement]:
        """Get a requirement by ID."""
        cache_key = f"requirement:{requirement_id}"
        
        if self.cache and self.cache.is_available():
            cached = self.cache.get(cache_key)
            if cached:
                return Requirement(**cached)
        
        requirement = self.requirement_repo.get(requirement_id)
        
        if requirement and self.cache and self.cache.is_available():
            self.cache.set(cache_key, requirement.model_dump())
        
        return requirement
    
    def list_requirements(self, project_id: Optional[int] = None) -> List[Requirement]:
        """List requirements, optionally filtered by project."""
        if project_id:
            cache_key = f"requirements:project:{project_id}"
            
            if self.cache and self.cache.is_available():
                cached = self.cache.get(cache_key)
                if cached:
                    return [Requirement(**r) for r in cached]
            
            requirements = self.requirement_repo.list_by_project(project_id)
            
            if self.cache and self.cache.is_available():
                self.cache.set(cache_key, [r.model_dump() for r in requirements])
            
            return requirements
        else:
            return self.requirement_repo.list_all()
    
    def create_task(
        self,
        project_id: int,
        title: str,
        description: Optional[str] = None,
        requirement_id: Optional[int] = None
    ) -> Task:
        """Create a new task."""
        task = Task(
            project_id=project_id,
            title=title,
            description=description,
            requirement_id=requirement_id
        )
        task = self.task_repo.create(task)
        
        if self.vector_store and self.vector_store.is_available():
            text = f"{title} {description or ''}"
            self.vector_store.upsert_embedding(
                entity_id=f"task_{task.id}",
                text=text,
                metadata={
                    "entity_type": "task",
                    "entity_id": task.id,
                    "project_id": project_id
                }
            )
        
        self._invalidate_cache_pattern(f"tasks:project:{project_id}:*")
        return task
    
    def get_task(self, task_id: int) -> Optional[Task]:
        """Get a task by ID."""
        cache_key = f"task:{task_id}"
        
        if self.cache and self.cache.is_available():
            cached = self.cache.get(cache_key)
            if cached:
                return Task(**cached)
        
        task = self.task_repo.get(task_id)
        
        if task and self.cache and self.cache.is_available():
            self.cache.set(cache_key, task.model_dump())
        
        return task
    
    def list_tasks(
        self,
        project_id: Optional[int] = None,
        requirement_id: Optional[int] = None
    ) -> List[Task]:
        """List tasks, optionally filtered by project or requirement."""
        if project_id:
            cache_key = f"tasks:project:{project_id}"
            
            if self.cache and self.cache.is_available():
                cached = self.cache.get(cache_key)
                if cached:
                    return [Task(**t) for t in cached]
            
            tasks = self.task_repo.list_by_project(project_id)
            
            if self.cache and self.cache.is_available():
                self.cache.set(cache_key, [t.model_dump() for t in tasks])
            
            return tasks
        elif requirement_id:
            return self.task_repo.list_by_requirement(requirement_id)
        else:
            return self.task_repo.list_all()
    
    def update_task(self, task_id: int, **kwargs) -> Optional[Task]:
        """Update a task."""
        if 'status' in kwargs and kwargs['status'] == TaskStatus.COMPLETED:
            kwargs['completed_at'] = datetime.now(timezone.utc)
        
        task = self.task_repo.update(task_id, **kwargs)
        
        if task:
            if self.vector_store and self.vector_store.is_available():
                text = f"{task.title} {task.description or ''}"
                self.vector_store.upsert_embedding(
                    entity_id=f"task_{task.id}",
                    text=text,
                    metadata={
                        "entity_type": "task",
                        "entity_id": task.id,
                        "project_id": task.project_id
                    }
                )
            
            self._invalidate_cache(f"task:{task_id}")
            self._invalidate_cache_pattern(f"tasks:project:{task.project_id}:*")
        
        return task
    
    def create_agent_run(
        self,
        task_id: int,
        agent_name: str,
        input_data: Optional[str] = None
    ) -> AgentRun:
        """Create a new agent run."""
        agent_run = AgentRun(
            task_id=task_id,
            agent_name=agent_name,
            input_data=input_data
        )
        agent_run = self.agent_run_repo.create(agent_run)
        
        self._invalidate_cache_pattern(f"agent_runs:task:{task_id}:*")
        return agent_run
    
    def get_agent_run(self, run_id: int) -> Optional[AgentRun]:
        """Get an agent run by ID."""
        return self.agent_run_repo.get(run_id)
    
    def update_agent_run(self, run_id: int, **kwargs) -> Optional[AgentRun]:
        """Update an agent run."""
        if 'status' in kwargs and kwargs['status'] in [AgentRunStatus.COMPLETED, AgentRunStatus.FAILED]:
            kwargs['completed_at'] = datetime.now(timezone.utc)
        
        agent_run = self.agent_run_repo.update(run_id, **kwargs)
        
        if agent_run:
            self._invalidate_cache_pattern(f"agent_runs:task:{agent_run.task_id}:*")
        
        return agent_run
    
    def search_similar(
        self,
        query: str,
        entity_type: Optional[str] = None,
        limit: int = 10
    ) -> List[Dict[str, Any]]:
        """Search for similar entities using vector similarity."""
        if not self.vector_store or not self.vector_store.is_available():
            return []
        
        where = {"entity_type": entity_type} if entity_type else None
        return self.vector_store.query(query, n_results=limit, where=where)
    
    def invalidate_cache(self, key: str) -> bool:
        """Invalidate a cache entry."""
        return self._invalidate_cache(key)
    
    def get_cached(self, key: str) -> Optional[Any]:
        """Get a cached value."""
        if not self.cache or not self.cache.is_available():
            return None
        return self.cache.get(key)
    
    def set_cached(self, key: str, value: Any, ttl: Optional[int] = None) -> bool:
        """Set a cached value."""
        if not self.cache or not self.cache.is_available():
            return False
        return self.cache.set(key, value, ttl)
    
    def _invalidate_cache(self, key: str) -> bool:
        """Internal helper to invalidate cache."""
        if not self.cache or not self.cache.is_available():
            return False
        return self.cache.delete(key)
    
    def _invalidate_cache_pattern(self, pattern: str) -> bool:
        """Internal helper to invalidate cache pattern."""
        if not self.cache or not self.cache.is_available():
            return False
        return self.cache.invalidate_pattern(pattern)
