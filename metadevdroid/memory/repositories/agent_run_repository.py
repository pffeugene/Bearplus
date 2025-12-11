from typing import Optional, List
from sqlmodel import Session, select
from metadevdroid.memory.models.entities import AgentRun, AgentRunStatus
from metadevdroid.memory.repositories.base import BaseRepository


class AgentRunRepository(BaseRepository[AgentRun]):
    """Repository for AgentRun entities."""
    
    def __init__(self, session: Session):
        super().__init__(session, AgentRun)
    
    def list_by_task(self, task_id: int) -> List[AgentRun]:
        """List agent runs by task."""
        statement = select(AgentRun).where(AgentRun.task_id == task_id)
        results = self.session.exec(statement)
        return list(results.all())
    
    def list_by_status(self, status: AgentRunStatus) -> List[AgentRun]:
        """List agent runs by status."""
        statement = select(AgentRun).where(AgentRun.status == status)
        results = self.session.exec(statement)
        return list(results.all())
    
    def list_by_agent(self, agent_name: str) -> List[AgentRun]:
        """List agent runs by agent name."""
        statement = select(AgentRun).where(AgentRun.agent_name == agent_name)
        results = self.session.exec(statement)
        return list(results.all())
