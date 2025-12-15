"""Monitoring agent API routes."""
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, HTTPException, status, BackgroundTasks
from fastapi.responses import PlainTextResponse

from app.agents.monitoring_agent import MonitoringAgent
from app.logging import get_logger
from app.shared_memory.monitoring import MonitoringSnapshot, HealthStatus
from app.shared_memory.memory import SharedMemory

router = APIRouter(prefix="/agents/monitoring", tags=["monitoring"])
logger = get_logger(__name__)
shared_memory = SharedMemory()


@router.get("/status", response_model=Dict[str, Any])
async def get_monitoring_status():
    """Get current monitoring status and health information."""
    try:
        agent = MonitoringAgent()
        status_data = await agent.get_monitoring_status()
        
        # Get additional context from shared memory
        latest_snapshot_data = shared_memory.get("latest_monitoring_snapshot")
        
        if latest_snapshot_data:
            status_data["latest_snapshot"] = {
                "timestamp": latest_snapshot_data.get("timestamp"),
                "overall_status": latest_snapshot_data.get("system_health", {}).get("overall_status"),
                "services_count": len(latest_snapshot_data.get("system_health", {}).get("services", {})),
                "active_alerts": len(latest_snapshot_data.get("active_prometheus_alerts", [])),
                "scan_duration_ms": latest_snapshot_data.get("scan_duration_ms")
            }
            
            # Add service details
            services = latest_snapshot_data.get("system_health", {}).get("services", {})
            if services:
                status_data["services"] = {
                    name: {
                        "status": service.get("status"),
                        "last_check": service.get("last_check"),
                        "response_time_ms": service.get("response_time_ms"),
                        "dependencies": service.get("dependencies", [])
                    }
                    for name, service in services.items()
                }
        
        return {
            "success": True,
            "data": status_data,
            "timestamp": datetime.now(timezone.utc).isoformat()
        }
        
    except Exception as e:
        logger.error(f"Failed to get monitoring status: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to retrieve monitoring status: {str(e)}"
        )


@router.post("/scan", response_model=Dict[str, Any])
async def trigger_manual_scan(background_tasks: BackgroundTasks):
    """Trigger a manual health scan."""
    try:
        agent = MonitoringAgent()
        
        # Run scan in background for longer operations
        def run_scan():
            import asyncio
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            try:
                result = loop.run_until_complete(agent.perform_health_scan())
                return result
            finally:
                loop.close()
        
        # Add to background tasks
        scan_result = await agent.perform_health_scan()
        
        return {
            "success": True,
            "data": scan_result,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "message": "Manual scan initiated successfully"
        }
        
    except Exception as e:
        logger.error(f"Manual scan failed: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Manual scan failed: {str(e)}"
        )


@router.post("/start", response_model=Dict[str, Any])
async def start_monitoring():
    """Start continuous monitoring."""
    try:
        agent = MonitoringAgent()
        result = await agent.start_monitoring()
        
        return {
            "success": True,
            "data": result,
            "timestamp": datetime.now(timezone.utc).isoformat()
        }
        
    except Exception as e:
        logger.error(f"Failed to start monitoring: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to start monitoring: {str(e)}"
        )


@router.post("/stop", response_model=Dict[str, Any])
async def stop_monitoring():
    """Stop continuous monitoring."""
    try:
        agent = MonitoringAgent()
        result = await agent.stop_monitoring()
        
        return {
            "success": True,
            "data": result,
            "timestamp": datetime.now(timezone.utc).isoformat()
        }
        
    except Exception as e:
        logger.error(f"Failed to stop monitoring: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to stop monitoring: {str(e)}"
        )


@router.get("/agents", response_model=Dict[str, Any])
async def get_agent_health():
    """Get health status of all agents."""
    try:
        latest_snapshot_data = shared_memory.get("latest_monitoring_snapshot")
        
        if not latest_snapshot_data:
            return {
                "success": True,
                "data": {"agents": [], "message": "No agent data available"},
                "timestamp": datetime.now(timezone.utc).isoformat()
            }
        
        agent_heartbeats = latest_snapshot_data.get("agent_heartbeats", [])
        
        agents_summary = []
        for heartbeat in agent_heartbeats:
            agents_summary.append({
                "agent_name": heartbeat.get("agent_name"),
                "agent_type": heartbeat.get("agent_type"),
                "status": heartbeat.get("status"),
                "last_heartbeat": heartbeat.get("last_heartbeat"),
                "execution_count_24h": heartbeat.get("execution_count_24h"),
                "error_count_24h": heartbeat.get("error_count_24h"),
                "error_rate": heartbeat.get("error_count_24h", 0) / max(heartbeat.get("execution_count_24h", 1), 1),
                "avg_execution_time_ms": heartbeat.get("avg_execution_time_ms"),
                "current_load": heartbeat.get("current_load"),
                "metadata": heartbeat.get("metadata", {})
            })
        
        return {
            "success": True,
            "data": {
                "agents": agents_summary,
                "total_agents": len(agents_summary),
                "healthy_agents": len([a for a in agents_summary if a["status"] == "healthy"]),
                "degraded_agents": len([a for a in agents_summary if a["status"] == "degraded"]),
                "critical_agents": len([a for a in agents_summary if a["status"] == "critical"])
            },
            "timestamp": datetime.now(timezone.utc).isoformat()
        }
        
    except Exception as e:
        logger.error(f"Failed to get agent health: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to retrieve agent health: {str(e)}"
        )


@router.get("/services", response_model=Dict[str, Any])
async def get_service_health():
    """Get health status of all monitored services."""
    try:
        latest_snapshot_data = shared_memory.get("latest_monitoring_snapshot")
        
        if not latest_snapshot_data:
            return {
                "success": True,
                "data": {"services": [], "message": "No service data available"},
                "timestamp": datetime.now(timezone.utc).isoformat()
            }
        
        services = latest_snapshot_data.get("system_health", {}).get("services", {})
        
        services_summary = []
        for service_name, service_data in services.items():
            services_summary.append({
                "service_name": service_name,
                "status": service_data.get("status"),
                "last_check": service_data.get("last_check"),
                "response_time_ms": service_data.get("response_time_ms"),
                "error_rate": service_data.get("error_rate"),
                "uptime_percentage": service_data.get("uptime_percentage"),
                "dependencies": service_data.get("dependencies", []),
                "metadata": service_data.get("metadata", {})
            })
        
        return {
            "success": True,
            "data": {
                "services": services_summary,
                "total_services": len(services_summary),
                "healthy_services": len([s for s in services_summary if s["status"] == "healthy"]),
                "degraded_services": len([s for s in services_summary if s["status"] == "degraded"]),
                "critical_services": len([s for s in services_summary if s["status"] == "critical"])
            },
            "timestamp": datetime.now(timezone.utc).isoformat()
        }
        
    except Exception as e:
        logger.error(f"Failed to get service health: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to retrieve service health: {str(e)}"
        )


@router.get("/alerts", response_model=Dict[str, Any])
async def get_active_alerts():
    """Get active monitoring alerts."""
    try:
        latest_snapshot_data = shared_memory.get("latest_monitoring_snapshot")
        
        if not latest_snapshot_data:
            return {
                "success": True,
                "data": {"alerts": [], "message": "No alert data available"},
                "timestamp": datetime.now(timezone.utc).isoformat()
            }
        
        alerts = latest_snapshot_data.get("active_prometheus_alerts", [])
        system_health = latest_snapshot_data.get("system_health", {})
        
        return {
            "success": True,
            "data": {
                "alerts": alerts,
                "total_alerts": len(alerts),
                "system_status": system_health.get("overall_status"),
                "error_budget_remaining": system_health.get("error_budget_remaining")
            },
            "timestamp": datetime.now(timezone.utc).isoformat()
        }
        
    except Exception as e:
        logger.error(f"Failed to get alerts: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to retrieve alerts: {str(e)}"
        )


@router.get("/metrics", response_model=Dict[str, Any])
async def get_monitoring_metrics():
    """Get current monitoring metrics."""
    try:
        agent = MonitoringAgent()
        metrics = await agent.get_self_metrics()
        
        latest_snapshot_data = shared_memory.get("latest_monitoring_snapshot")
        
        if latest_snapshot_data:
            metrics.update({
                "prometheus_metrics_count": len(latest_snapshot_data.get("prometheus_metrics", [])),
                "scan_duration_ms": latest_snapshot_data.get("scan_duration_ms"),
                "system_status": latest_snapshot_data.get("system_health", {}).get("overall_status")
            })
        
        return {
            "success": True,
            "data": metrics,
            "timestamp": datetime.now(timezone.utc).isoformat()
        }
        
    except Exception as e:
        logger.error(f"Failed to get monitoring metrics: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to retrieve monitoring metrics: {str(e)}"
        )


@router.get("/history", response_model=Dict[str, Any])
async def get_monitoring_history(limit: int = 50):
    """Get monitoring history."""
    try:
        history = shared_memory.get("monitoring_history", [])
        
        # Return most recent snapshots
        recent_history = history[-limit:] if limit > 0 else history
        
        return {
            "success": True,
            "data": {
                "history": recent_history,
                "total_snapshots": len(history),
                "returned_snapshots": len(recent_history)
            },
            "timestamp": datetime.now(timezone.utc).isoformat()
        }
        
    except Exception as e:
        logger.error(f"Failed to get monitoring history: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to retrieve monitoring history: {str(e)}"
        )


@router.get("/config", response_model=Dict[str, Any])
async def get_monitoring_config():
    """Get current monitoring configuration."""
    try:
        config_data = shared_memory.get("monitoring_config", {})
        
        if not config_data:
            # Return default configuration
            from app.shared_memory.monitoring import MonitoringConfig
            default_config = MonitoringConfig()
            config_data = default_config.dict()
        
        return {
            "success": True,
            "data": config_data,
            "timestamp": datetime.now(timezone.utc).isoformat()
        }
        
    except Exception as e:
        logger.error(f"Failed to get monitoring config: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to retrieve monitoring configuration: {str(e)}"
        )


@router.put("/config", response_model=Dict[str, Any])
async def update_monitoring_config(config_update: Dict[str, Any]):
    """Update monitoring configuration."""
    try:
        agent = MonitoringAgent()
        result = await agent.configure_monitoring(config_update)
        
        return {
            "success": True,
            "data": result,
            "timestamp": datetime.now(timezone.utc).isoformat()
        }
        
    except Exception as e:
        logger.error(f"Failed to update monitoring config: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to update monitoring configuration: {str(e)}"
        )


@router.get("/prometheus/metrics", response_class=PlainTextResponse)
async def prometheus_metrics():
    """Prometheus metrics endpoint."""
    try:
        from app.metrics import (
            request_count,
            request_duration,
            agent_execution_count,
            agent_execution_duration,
            projects_total,
            projects_by_status,
            db_connection_pool_size
        )
        
        # Add monitoring-specific metrics
        from prometheus_client import Counter, Gauge, Histogram
        
        # Monitoring agent metrics
        monitoring_scan_count = Counter(
            "monitoring_scan_count",
            "Total number of monitoring scans performed",
        )
        
        monitoring_scan_duration = Histogram(
            "monitoring_scan_duration_seconds",
            "Time taken to perform monitoring scans",
        )
        
        monitoring_alerts_triggered = Counter(
            "monitoring_alerts_triggered_total",
            "Total number of alerts triggered",
            ["severity", "policy_name"]
        )
        
        # Update counters from shared memory
        agent = MonitoringAgent()
        agent_metrics = await agent.get_self_metrics()
        
        monitoring_scan_count._value._value = agent_metrics.get("scan_count", 0)
        monitoring_alerts_triggered._value._value = agent_metrics.get("alert_count_24h", 0)
        
        return generate_latest()
        
    except Exception as e:
        logger.error(f"Failed to generate Prometheus metrics: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to generate Prometheus metrics: {str(e)}"
        )


@router.get("/health", response_model=Dict[str, Any])
async def monitoring_health():
    """Health check for the monitoring system itself."""
    try:
        latest_snapshot_data = shared_memory.get("latest_monitoring_snapshot")
        
        if not latest_snapshot_data:
            return {
                "success": True,
                "status": "degraded",
                "message": "No recent monitoring data available",
                "timestamp": datetime.now(timezone.utc).isoformat()
            }
        
        snapshot_time = datetime.fromisoformat(latest_snapshot_data.get("timestamp", ""))
        time_diff = (datetime.now(timezone.utc) - snapshot_time).total_seconds()
        
        if time_diff > 300:  # 5 minutes
            status_value = "unhealthy"
            message = f"Last scan was {time_diff:.0f} seconds ago"
        elif latest_snapshot_data.get("system_health", {}).get("overall_status") == "critical":
            status_value = "unhealthy"
            message = "System status is critical"
        else:
            status_value = "healthy"
            message = "Monitoring system is operational"
        
        return {
            "success": True,
            "status": status_value,
            "message": message,
            "last_scan_ago_seconds": time_diff,
            "timestamp": datetime.now(timezone.utc).isoformat()
        }
        
    except Exception as e:
        logger.error(f"Monitoring health check failed: {e}")
        return {
            "success": False,
            "status": "unhealthy",
            "message": f"Health check failed: {str(e)}",
            "timestamp": datetime.now(timezone.utc).isoformat()
        }