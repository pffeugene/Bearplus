"""Overseer Agent orchestration endpoints."""

import logging
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from metadevdroid.agents import (
    get_default_orchestration_config,
    OrchestrationConfig,
    OverseerConfig,
    get_metrics_collector,
)
from metadevdroid.agents.observability import get_structured_logger

logger = logging.getLogger(__name__)

# Create router
router = APIRouter(prefix="/agents/overseer/orchestration", tags=["overseer-orchestration"])


class ConfigUpdateRequest(BaseModel):
    """Request for updating orchestration configuration."""

    overseer: Optional[OverseerConfig] = None
    agent_dependencies: Optional[Dict[str, Any]] = None
    pipeline_checkpoints: Optional[List[Dict[str, Any]]] = None


@router.get("/config", response_model=OrchestrationConfig)
async def get_orchestration_config() -> OrchestrationConfig:
    """Get current orchestration configuration."""
    try:
        # In a real implementation, this would load from persistent storage
        return get_default_orchestration_config()
    except Exception as e:
        logger.error(f"Failed to get orchestration config: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.put("/config")
async def update_orchestration_config(request: ConfigUpdateRequest) -> Dict[str, str]:
    """Update orchestration configuration."""
    try:
        # In a real implementation, this would validate and persist the config
        config = get_default_orchestration_config()
        
        if request.overseer:
            config.overseer = request.overseer
        
        if request.agent_dependencies:
            config.agent_dependencies.update(request.agent_dependencies)
        
        if request.pipeline_checkpoints:
            # Would need to convert dicts to PipelineCheckpoint objects
            pass
        
        logger.info("Orchestration configuration updated")
        return {"status": "success", "message": "Configuration updated successfully"}
        
    except Exception as e:
        logger.error(f"Failed to update orchestration config: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/trigger/{checkpoint_name}")
async def trigger_orchestration_event(
    checkpoint_name: str,
    agent_types: List[str],
    trigger_conditions: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Manually trigger an orchestration event."""
    try:
        structured_log = get_structured_logger()
        
        structured_log.log_orchestration_event(
            "manual_trigger", 
            checkpoint_name, 
            agent_types, 
            success=True
        )
        
        logger.info(f"Manual orchestration trigger: {checkpoint_name} for {agent_types}")
        
        return {
            "status": "triggered",
            "checkpoint": checkpoint_name,
            "agent_types": agent_types,
            "timestamp": trigger_conditions or {},
        }
        
    except Exception as e:
        logger.error(f"Failed to trigger orchestration event: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/metrics")
async def get_orchestration_metrics() -> Dict[str, Any]:
    """Get orchestration metrics."""
    try:
        metrics = get_metrics_collector()
        return metrics.get_metrics_summary()
    except Exception as e:
        logger.error(f"Failed to get orchestration metrics: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/dependencies/{agent_type}")
async def get_agent_dependencies(agent_type: str) -> Dict[str, Any]:
    """Get dependencies for a specific agent type."""
    try:
        config = get_default_orchestration_config()
        dependency = config.agent_dependencies.get(agent_type)
        
        if not dependency:
            raise HTTPException(
                status_code=404, 
                detail=f"No dependencies found for agent type {agent_type}"
            )
        
        return {
            "agent_type": dependency.agent_type,
            "depends_on": dependency.depends_on,
            "timeout_seconds": dependency.timeout_seconds,
            "max_retries": dependency.max_retries,
            "retry_delay_seconds": dependency.retry_delay_seconds,
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to get agent dependencies: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/checkpoints")
async def get_pipeline_checkpoints() -> List[Dict[str, Any]]:
    """Get all pipeline checkpoints."""
    try:
        config = get_default_orchestration_config()
        return [
            {
                "name": cp.name,
                "trigger_conditions": cp.trigger_conditions,
                "agent_types": cp.agent_types,
                "evaluation_priority": cp.evaluation_priority,
            }
            for cp in config.pipeline_checkpoints
        ]
    except Exception as e:
        logger.error(f"Failed to get pipeline checkpoints: {e}")
        raise HTTPException(status_code=500, detail=str(e))