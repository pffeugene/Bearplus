"""SystemState: Centralized state management for MetaDevDroid runtime."""

import asyncio
import json
import logging
from typing import Any, Dict, Optional, Union
from datetime import datetime
from enum import Enum

import redis.asyncio as redis
import structlog
from pydantic import BaseModel, Field


class SystemStatus(Enum):
    """System status enumeration."""
    INITIALIZING = "initializing"
    RUNNING = "running"
    PAUSED = "paused"
    STOPPING = "stopping"
    STOPPED = "stopped"
    ERROR = "error"


class AgentStatus(Enum):
    """Agent status enumeration."""
    IDLE = "idle"
    BUSY = "busy"
    ERROR = "error"
    OFFLINE = "offline"


class SystemState:
    """Centralized state management for the MetaDevDroid runtime."""

    def __init__(
        self,
        redis_url: str = "redis://localhost:6379",
        namespace: str = "metadevdroid:system",
    ) -> None:
        """Initialize SystemState with Redis backend.
        
        Args:
            redis_url: Redis connection URL
            namespace: Redis namespace for state keys
        """
        self.redis_url = redis_url
        self.namespace = namespace
        self.logger = structlog.get_logger(__name__)
        self._redis: Optional[redis.Redis] = None
        self._system_status = SystemStatus.INITIALIZING
        self._agents: Dict[str, AgentStatus] = {}
        self._context: Dict[str, Any] = {}

    async def connect(self) -> None:
        """Connect to Redis backend."""
        try:
            self._redis = redis.from_url(self.redis_url, decode_responses=True)
            await self._redis.ping()
            self.logger.info("Connected to Redis", redis_url=self.redis_url)
        except Exception as e:
            self.logger.error("Failed to connect to Redis", error=str(e))
            raise

    async def disconnect(self) -> None:
        """Disconnect from Redis backend."""
        if self._redis:
            await self._redis.close()
            self._redis = None
            self.logger.info("Disconnected from Redis")

    async def set_system_status(self, status: SystemStatus) -> None:
        """Set the current system status.
        
        Args:
            status: New system status
        """
        self._system_status = status
        await self._set_state("system:status", status.value)
        self.logger.info("System status updated", status=status.value)

    async def get_system_status(self) -> SystemStatus:
        """Get the current system status.
        
        Returns:
            Current system status
        """
        cached_status = await self._get_state("system:status")
        if cached_status:
            try:
                return SystemStatus(cached_status)
            except ValueError:
                pass
        return self._system_status

    async def register_agent(
        self,
        agent_id: str,
        status: AgentStatus = AgentStatus.IDLE,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> None:
        """Register an agent in the system.
        
        Args:
            agent_id: Unique agent identifier
            status: Initial agent status
            metadata: Optional agent metadata
        """
        self._agents[agent_id] = status
        
        agent_data = {
            "id": agent_id,
            "status": status.value,
            "registered_at": datetime.utcnow().isoformat(),
            "metadata": metadata or {},
        }
        
        await self._set_state(f"agent:{agent_id}", agent_data)
        await self._add_to_set("agents:registered", agent_id)
        
        self.logger.info("Agent registered", agent_id=agent_id, status=status.value)

    async def update_agent_status(
        self,
        agent_id: str,
        status: AgentStatus,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> None:
        """Update agent status and metadata.
        
        Args:
            agent_id: Agent identifier
            status: New agent status
            metadata: Optional metadata updates
        """
        if agent_id not in self._agents:
            await self.register_agent(agent_id, status, metadata)
            return

        self._agents[agent_id] = status
        
        # Get existing agent data
        agent_data = await self._get_state(f"agent:{agent_id}") or {}
        agent_data.update({
            "id": agent_id,
            "status": status.value,
            "updated_at": datetime.utcnow().isoformat(),
        })
        
        if metadata:
            agent_data["metadata"] = {**agent_data.get("metadata", {}), **metadata}
        
        await self._set_state(f"agent:{agent_id}", agent_data)
        self.logger.info("Agent status updated", agent_id=agent_id, status=status.value)

    async def get_agent_status(self, agent_id: str) -> Optional[AgentStatus]:
        """Get agent status by ID.
        
        Args:
            agent_id: Agent identifier
            
        Returns:
            Agent status or None if not found
        """
        agent_data = await self._get_state(f"agent:{agent_id}")
        if agent_data and "status" in agent_data:
            try:
                return AgentStatus(agent_data["status"])
            except ValueError:
                pass
        return self._agents.get(agent_id)

    async def get_all_agents(self) -> Dict[str, AgentStatus]:
        """Get status of all registered agents.
        
        Returns:
            Dictionary mapping agent IDs to their statuses
        """
        # Try to get from Redis first
        agent_ids = await self._get_set_members("agents:registered")
        agents = {}
        
        for agent_id in agent_ids:
            status = await self.get_agent_status(agent_id)
            if status:
                agents[agent_id] = status
        
        # Fallback to cached data if Redis is empty
        if not agents:
            agents = self._agents.copy()
        
        return agents

    async def set_context(self, key: str, value: Any) -> None:
        """Set a context value.
        
        Args:
            key: Context key
            value: Context value
        """
        self._context[key] = value
        await self._set_state(f"context:{key}", value)
        self.logger.debug("Context updated", key=key, value=value)

    async def get_context(self, key: str) -> Any:
        """Get a context value.
        
        Args:
            key: Context key
            
        Returns:
            Context value or None if not found
        """
        cached_value = await self._get_state(f"context:{key}")
        if cached_value is not None:
            return cached_value
        return self._context.get(key)

    async def get_all_context(self) -> Dict[str, Any]:
        """Get all context values.
        
        Returns:
            Dictionary of all context values
        """
        # Try to get from Redis first
        context_keys = await self._get_set_members("context:keys")
        context = {}
        
        for key in context_keys:
            value = await self.get_context(key)
            if value is not None:
                context[key] = value
        
        # Fallback to cached data if Redis is empty
        if not context:
            context = self._context.copy()
        
        return context

    async def clear_context(self, key: Optional[str] = None) -> None:
        """Clear context values.
        
        Args:
            key: Specific context key to clear, or None to clear all
        """
        if key:
            await self._delete_state(f"context:{key}")
            self._context.pop(key, None)
            self.logger.debug("Context cleared", key=key)
        else:
            # Clear all context
            context_keys = await self._get_set_members("context:keys")
            for context_key in context_keys:
                await self._delete_state(f"context:{context_key}")
            self._context.clear()
            self.logger.debug("All context cleared")

    async def get_system_stats(self) -> Dict[str, Any]:
        """Get system statistics.
        
        Returns:
            Dictionary containing system statistics
        """
        agents = await self.get_all_agents()
        agent_stats = {
            agent_id: status.value
            for agent_id, status in agents.items()
        }
        
        return {
            "system_status": (await self.get_system_status()).value,
            "total_agents": len(agents),
            "agent_breakdown": agent_stats,
            "context_size": len(await self.get_all_context()),
            "timestamp": datetime.utcnow().isoformat(),
        }

    # Internal Redis helper methods
    
    async def _set_state(self, key: str, value: Any) -> None:
        """Set state in Redis.
        
        Args:
            key: Redis key
            value: Value to store
        """
        if not self._redis:
            return
        
        try:
            redis_key = f"{self.namespace}:{key}"
            serialized_value = json.dumps(value, default=str)
            await self._redis.set(redis_key, serialized_value)
        except Exception as e:
            self.logger.error("Failed to set state in Redis", key=key, error=str(e))

    async def _get_state(self, key: str) -> Optional[Any]:
        """Get state from Redis.
        
        Args:
            key: Redis key
            
        Returns:
            Deserialized value or None if not found
        """
        if not self._redis:
            return None
        
        try:
            redis_key = f"{self.namespace}:{key}"
            value = await self._redis.get(redis_key)
            if value:
                return json.loads(value)
        except Exception as e:
            self.logger.error("Failed to get state from Redis", key=key, error=str(e))
        
        return None

    async def _delete_state(self, key: str) -> None:
        """Delete state from Redis.
        
        Args:
            key: Redis key
        """
        if not self._redis:
            return
        
        try:
            redis_key = f"{self.namespace}:{key}"
            await self._redis.delete(redis_key)
        except Exception as e:
            self.logger.error("Failed to delete state from Redis", key=key, error=str(e))

    async def _add_to_set(self, set_key: str, member: str) -> None:
        """Add member to Redis set.
        
        Args:
            set_key: Redis set key
            member: Member to add
        """
        if not self._redis:
            return
        
        try:
            redis_key = f"{self.namespace}:{set_key}"
            await self._redis.sadd(redis_key, member)
        except Exception as e:
            self.logger.error("Failed to add to Redis set", set_key=set_key, member=member, error=str(e))

    async def _get_set_members(self, set_key: str) -> list[str]:
        """Get all members from Redis set.
        
        Args:
            set_key: Redis set key
            
        Returns:
            List of set members
        """
        if not self._redis:
            return []
        
        try:
            redis_key = f"{self.namespace}:{set_key}"
            return await self._redis.smembers(redis_key)
        except Exception as e:
            self.logger.error("Failed to get Redis set members", set_key=set_key, error=str(e))
        
        return []

    async def health_check(self) -> Dict[str, Any]:
        """Perform health check.
        
        Returns:
            Health check results
        """
        redis_healthy = False
        if self._redis:
            try:
                await self._redis.ping()
                redis_healthy = True
            except Exception:
                pass

        return {
            "system_state": "healthy" if redis_healthy else "unhealthy",
            "redis_connection": "healthy" if redis_healthy else "unhealthy",
            "system_status": (await self.get_system_status()).value,
            "timestamp": datetime.utcnow().isoformat(),
        }