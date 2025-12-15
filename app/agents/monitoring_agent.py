"""Monitoring Agent for system health monitoring and alerting."""
import asyncio
import json
import os
import re
import subprocess
from datetime import datetime, timezone, timedelta
from typing import Any, Dict, List, Optional
from pathlib import Path

import httpx
from prometheus_client import generate_latest, CONTENT_TYPE_LATEST

from app.agents.base import BaseAgent
from app.config import get_settings
from app.logging import get_logger
from app.shared_memory import (
    MonitoringSnapshot,
    MonitoringConfig,
    AgentHeartbeat,
    ServiceHealth,
    SystemHealth,
    HealthStatus,
    PrometheusMetric,
    AlertSeverity,
    AlertPolicy,
)
from app.shared_memory.memory import SharedMemory

logger = get_logger(__name__)
settings = get_settings()


class MonitoringAgent(BaseAgent):
    """Monitoring agent that aggregates metrics, performs health checks, and triggers alerts."""

    def __init__(self):
        """Initialize monitoring agent."""
        super().__init__("monitoring")
        self.shared_memory = SharedMemory()
        self.config = self._load_config()
        self.scan_task: Optional[asyncio.Task] = None
        self.is_running = False
        self.alert_history: Dict[str, datetime] = {}

    def _load_config(self) -> MonitoringConfig:
        """Load monitoring configuration from settings and shared memory."""
        # Try to get config from shared memory first
        config_data = self.shared_memory.get("monitoring_config")
        if config_data:
            try:
                return MonitoringConfig(**config_data)
            except Exception as e:
                logger.warning(f"Failed to load config from shared memory: {e}")

        # Return default config
        return MonitoringConfig()

    async def execute(self, context: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """Execute monitoring agent operations.

        Args:
            context: Execution context (optional)

        Returns:
            Execution result
        """
        try:
            action = context.get("action", "scan") if context else "scan"

            if action == "start":
                return await self.start_monitoring()
            elif action == "stop":
                return await self.stop_monitoring()
            elif action == "scan":
                return await self.perform_health_scan()
            elif action == "status":
                return await self.get_monitoring_status()
            elif action == "configure":
                return await self.configure_monitoring(context.get("config", {}))
            else:
                return await self.perform_health_scan()

        except Exception as e:
            logger.error(f"Monitoring agent execution failed: {str(e)}")
            return {"status": "failed", "error": str(e), "agent": "monitoring"}

    async def start_monitoring(self) -> Dict[str, Any]:
        """Start continuous monitoring."""
        if self.is_running:
            return {"status": "already_running", "message": "Monitoring is already active"}

        self.is_running = True
        
        # Start periodic scanning task
        self.scan_task = asyncio.create_task(self._periodic_scan())
        
        # Perform initial scan
        await self.perform_health_scan()
        
        logger.info("Monitoring agent started")
        return {"status": "started", "message": "Continuous monitoring activated"}

    async def stop_monitoring(self) -> Dict[str, Any]:
        """Stop continuous monitoring."""
        if not self.is_running:
            return {"status": "not_running", "message": "Monitoring is not active"}

        self.is_running = False
        
        if self.scan_task:
            self.scan_task.cancel()
            try:
                await self.scan_task
            except asyncio.CancelledError:
                pass
            self.scan_task = None
        
        logger.info("Monitoring agent stopped")
        return {"status": "stopped", "message": "Continuous monitoring deactivated"}

    async def _periodic_scan(self):
        """Perform periodic health scans."""
        while self.is_running:
            try:
                await self.perform_health_scan()
                await asyncio.sleep(self.config.scan_interval_seconds)
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Periodic scan error: {str(e)}")
                await asyncio.sleep(self.config.scan_interval_seconds)

    async def perform_health_scan(self) -> Dict[str, Any]:
        """Perform a complete health scan of the system."""
        logger.info("Starting health scan")
        start_time = datetime.now(timezone.utc)
        
        try:
            # Gather system information
            services = await self._scan_services()
            agent_heartbeats = await self._scan_agent_heartbeats()
            prometheus_metrics = await self._scan_prometheus_metrics()
            log_analysis = await self._analyze_logs()
            prometheus_alerts = await self._check_prometheus_alerts()
            
            # Create system health
            system_health = self._create_system_health(
                services, prometheus_metrics, log_analysis, prometheus_alerts
            )
            
            # Create monitoring snapshot
            snapshot = MonitoringSnapshot(
                system_health=system_health,
                agent_heartbeats=agent_heartbeats,
                prometheus_metrics=prometheus_metrics,
                recent_logs=log_analysis.get("errors", [])[:10],
                active_prometheus_alerts=prometheus_alerts,
                scan_duration_ms=(datetime.now(timezone.utc) - start_time).total_seconds() * 1000
            )
            
            # Store snapshot in shared memory
            self.shared_memory.set("latest_monitoring_snapshot", snapshot.dict())
            self.shared_memory.set("monitoring_history", self._append_to_history(snapshot))
            
            # Check alerts
            await self._check_alerts(system_health, snapshot)
            
            # Check if graceful degradation is needed
            await self._check_graceful_degradation(system_health)
            
            logger.info(f"Health scan completed in {snapshot.scan_duration_ms:.2f}ms")
            
            return {
                "status": "success",
                "scan_duration_ms": snapshot.scan_duration_ms,
                "overall_status": system_health.overall_status.value,
                "active_alerts": len(system_health.active_alerts),
                "services_monitored": len(services),
                "timestamp": datetime.now(timezone.utc).isoformat()
            }

        except Exception as e:
            logger.error(f"Health scan failed: {str(e)}")
            return {"status": "failed", "error": str(e)}

    async def _scan_services(self) -> Dict[str, ServiceHealth]:
        """Scan service health."""
        services = {}
        
        # Check local services
        local_services = ["api", "database", "orchestrator"]
        
        for service_name in local_services:
            try:
                health = await self._check_service_health(service_name)
                services[service_name] = health
            except Exception as e:
                logger.warning(f"Failed to check service {service_name}: {e}")
                services[service_name] = ServiceHealth(
                    service_name=service_name,
                    status=HealthStatus.UNKNOWN,
                    last_check=datetime.now(timezone.utc)
                )
        
        return services

    async def _check_service_health(self, service_name: str) -> ServiceHealth:
        """Check health of a specific service."""
        try:
            if service_name == "api":
                return await self._check_api_health()
            elif service_name == "database":
                return await self._check_database_health()
            elif service_name == "orchestrator":
                return await self._check_orchestrator_health()
            else:
                # Generic service check
                return ServiceHealth(
                    service_name=service_name,
                    status=HealthStatus.UNKNOWN,
                    last_check=datetime.now(timezone.utc)
                )
        except Exception as e:
            logger.error(f"Service health check failed for {service_name}: {e}")
            return ServiceHealth(
                service_name=service_name,
                status=HealthStatus.CRITICAL,
                last_check=datetime.now(timezone.utc)
            )

    async def _check_api_health(self) -> ServiceHealth:
        """Check API service health."""
        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                start_time = datetime.now(timezone.utc)
                response = await client.get(f"http://localhost:{settings.port}/health")
                response_time = (datetime.now(timezone.utc) - start_time).total_seconds() * 1000
                
                status = HealthStatus.HEALTHY if response.status_code == 200 else HealthStatus.DEGRADED
                
                return ServiceHealth(
                    service_name="api",
                    status=status,
                    last_check=datetime.now(timezone.utc),
                    response_time_ms=response_time,
                    dependencies=["database"]
                )
        except Exception:
            return ServiceHealth(
                service_name="api",
                status=HealthStatus.CRITICAL,
                last_check=datetime.now(timezone.utc),
                dependencies=["database"]
            )

    async def _check_database_health(self) -> ServiceHealth:
        """Check database health."""
        # Simplified database health check
        try:
            # This would typically check actual database connectivity
            return ServiceHealth(
                service_name="database",
                status=HealthStatus.HEALTHY,
                last_check=datetime.now(timezone.utc),
                uptime_percentage=99.9
            )
        except Exception:
            return ServiceHealth(
                service_name="database",
                status=HealthStatus.CRITICAL,
                last_check=datetime.now(timezone.utc)
            )

    async def _check_orchestrator_health(self) -> ServiceHealth:
        """Check orchestrator health."""
        # Simplified orchestrator health check
        return ServiceHealth(
            service_name="orchestrator",
            status=HealthStatus.HEALTHY,
            last_check=datetime.now(timezone.utc),
            dependencies=["database"]
        )

    async def _scan_agent_heartbeats(self) -> List[AgentHeartbeat]:
        """Scan agent heartbeats from shared memory."""
        heartbeats = []
        
        try:
            # Get agent runs from last 24 hours
            agent_runs = self.shared_memory.get("agent_runs_history", [])
            
            # Group by agent type
            agent_stats = {}
            for run in agent_runs[-100:]:  # Last 100 runs
                agent_type = run.get("agent_type", "unknown")
                if agent_type not in agent_stats:
                    agent_stats[agent_type] = {
                        "total": 0,
                        "errors": 0,
                        "total_time": 0,
                        "last_heartbeat": None
                    }
                
                agent_stats[agent_type]["total"] += 1
                if run.get("status") == "failed":
                    agent_stats[agent_type]["errors"] += 1
                agent_stats[agent_type]["total_time"] += run.get("duration_ms", 0)
                agent_stats[agent_type]["last_heartbeat"] = run.get("completed_at")
            
            for agent_type, stats in agent_stats.items():
                error_rate = stats["errors"] / stats["total"] if stats["total"] > 0 else 0
                avg_time = stats["total_time"] / stats["total"] if stats["total"] > 0 else None
                
                # Determine health status
                if error_rate > 0.5:
                    status = HealthStatus.CRITICAL
                elif error_rate > 0.1:
                    status = HealthStatus.DEGRADED
                else:
                    status = HealthStatus.HEALTHY
                
                heartbeats.append(AgentHeartbeat(
                    agent_name=f"{agent_type}_agent",
                    agent_type=agent_type,
                    status=status,
                    last_heartbeat=stats["last_heartbeat"] or datetime.now(timezone.utc),
                    execution_count_24h=stats["total"],
                    error_count_24h=stats["errors"],
                    avg_execution_time_ms=avg_time,
                    current_load=min(100, stats["total"])  # Simplified load calculation
                ))
                
        except Exception as e:
            logger.warning(f"Failed to scan agent heartbeats: {e}")
        
        return heartbeats

    async def _scan_prometheus_metrics(self) -> List[PrometheusMetric]:
        """Scan Prometheus metrics."""
        metrics = []
        
        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                response = await client.get(f"{self.config.prometheus_endpoint}/api/v1/query", 
                                          params={"query": "up"})
                if response.status_code == 200:
                    data = response.json()
                    if data.get("status") == "success":
                        for result in data.get("data", {}).get("result", []):
                            metric = PrometheusMetric(
                                name="up",
                                value=float(result.get("value", [0, "0"])[1]),
                                timestamp=datetime.now(timezone.utc),
                                labels=result.get("metric", {})
                            )
                            metrics.append(metric)
        except Exception as e:
            logger.warning(f"Failed to scan Prometheus metrics: {e}")
        
        return metrics

    async def _analyze_logs(self) -> Dict[str, Any]:
        """Analyze recent logs for errors and patterns."""
        log_analysis = {
            "errors": [],
            "warnings": [],
            "patterns": {},
            "last_analysis": datetime.now(timezone.utc)
        }
        
        try:
            # Check for common log patterns
            log_patterns = {
                "error_rate": r"(?i)(error|exception|failed)",
                "warning_rate": r"(?i)(warning|warn)",
                "slow_queries": r"(?i)(slow|timeout)",
            }
            
            # This is a simplified log analysis
            # In production, you'd parse actual log files
            sample_errors = [
                {
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                    "level": "ERROR",
                    "message": "Database connection timeout",
                    "service": "api"
                },
                {
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                    "level": "WARNING", 
                    "message": "High memory usage detected",
                    "service": "orchestrator"
                }
            ]
            
            log_analysis["errors"] = sample_errors
            
        except Exception as e:
            logger.warning(f"Log analysis failed: {e}")
        
        return log_analysis

    async def _check_prometheus_alerts(self) -> List[Dict[str, Any]]:
        """Check for active Prometheus alerts."""
        alerts = []
        
        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                response = await client.get(f"{self.config.prometheus_endpoint}/api/v1/alerts")
                if response.status_code == 200:
                    data = response.json()
                    if data.get("status") == "success":
                        for alert in data.get("data", {}).get("alerts", []):
                            alerts.append({
                                "alertname": alert.get("labels", {}).get("alertname", "unknown"),
                                "severity": alert.get("labels", {}).get("severity", "unknown"),
                                "status": alert.get("state", "firing"),
                                "description": alert.get("annotations", {}).get("description", ""),
                                "activeAt": alert.get("activeAt")
                            })
        except Exception as e:
            logger.warning(f"Failed to check Prometheus alerts: {e}")
        
        return alerts

    def _create_system_health(self, services: Dict[str, ServiceHealth], 
                            metrics: List[PrometheusMetric],
                            log_analysis: Dict[str, Any],
                            alerts: List[Dict[str, Any]]) -> SystemHealth:
        """Create overall system health summary."""
        
        # Determine overall status
        critical_count = sum(1 for s in services.values() if s.status == HealthStatus.CRITICAL)
        degraded_count = sum(1 for s in services.values() if s.status == HealthStatus.DEGRADED)
        
        if critical_count > 0:
            overall_status = HealthStatus.CRITICAL
        elif degraded_count > 0:
            overall_status = HealthStatus.DEGRADED
        else:
            overall_status = HealthStatus.HEALTHY
        
        # Create metrics summary
        metrics_summary = {
            "total_metrics": len(metrics),
            "services_down": critical_count,
            "services_degraded": degraded_count,
            "log_errors": len(log_analysis.get("errors", [])),
            "active_alerts": len(alerts)
        }
        
        return SystemHealth(
            overall_status=overall_status,
            last_scan=datetime.now(timezone.utc),
            services=services,
            metrics_summary=metrics_summary,
            active_alerts=alerts,
            error_budget_remaining=95.0  # Simplified calculation
        )

    async def _check_alerts(self, system_health: SystemHealth, snapshot: MonitoringSnapshot):
        """Check if any alert conditions are met."""
        for policy in self.config.alert_policies:
            if not policy.enabled:
                continue
            
            try:
                alert_triggered = self._evaluate_alert_condition(policy, system_health, snapshot)
                
                if alert_triggered:
                    # Check if we've already alerted recently (prevent spam)
                    last_alert = self.alert_history.get(policy.name)
                    if last_alert and (datetime.now(timezone.utc) - last_alert).seconds < 300:
                        continue  # Skip if alerted within last 5 minutes
                    
                    await self._trigger_alert(policy, system_health, snapshot)
                    self.alert_history[policy.name] = datetime.now(timezone.utc)
                    
            except Exception as e:
                logger.error(f"Alert check failed for {policy.name}: {e}")

    def _evaluate_alert_condition(self, policy: AlertPolicy, 
                                system_health: SystemHealth,
                                snapshot: MonitoringSnapshot) -> bool:
        """Evaluate if an alert condition is met."""
        try:
            # Simplified condition evaluation
            # In production, you'd use a proper expression parser
            
            if "error_rate >" in policy.condition:
                # Extract threshold from condition
                threshold = float(policy.condition.split(">")[1].strip())
                avg_error_rate = sum(
                    hb.error_count_24h / max(hb.execution_count_24h, 1) 
                    for hb in snapshot.agent_heartbeats
                ) / max(len(snapshot.agent_heartbeats), 1)
                
                return avg_error_rate > threshold
            
            elif "services_down >" in policy.condition:
                threshold = float(policy.condition.split(">")[1].strip())
                services_down = sum(1 for s in system_health.services.values() 
                                  if s.status == HealthStatus.CRITICAL)
                return services_down > threshold
            
            return False
            
        except Exception as e:
            logger.warning(f"Failed to evaluate condition '{policy.condition}': {e}")
            return False

    async def _trigger_alert(self, policy: AlertPolicy, 
                           system_health: SystemHealth,
                           snapshot: MonitoringSnapshot):
        """Trigger an alert through configured channels."""
        if self.config.dry_run_mode:
            logger.info(f"[DRY RUN] Would trigger alert: {policy.name}")
            return
        
        alert_message = {
            "alert_name": policy.name,
            "severity": policy.severity.value,
            "description": policy.description,
            "condition": policy.condition,
            "threshold": policy.threshold,
            "current_status": system_health.overall_status.value,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "affected_services": [
                name for name, service in system_health.services.items()
                if service.status in [HealthStatus.DEGRADED, HealthStatus.CRITICAL]
            ]
        }
        
        # Send to configured channels
        for channel in policy.channels:
            if channel in self.config.webhook_endpoints:
                try:
                    await self._send_webhook_alert(channel, alert_message)
                except Exception as e:
                    logger.error(f"Failed to send {channel} alert: {e}")

    async def _send_webhook_alert(self, channel: str, message: Dict[str, Any]):
        """Send alert via webhook."""
        webhook_url = self.config.webhook_endpoints[channel]
        
        async with httpx.AsyncClient(timeout=10.0) as client:
            await client.post(webhook_url, json=message)

    async def _check_graceful_degradation(self, system_health: SystemHealth):
        """Check if graceful degradation should be initiated."""
        critical_services = [
            name for name, service in system_health.services.items()
            if service.status == HealthStatus.CRITICAL
        ]
        
        if critical_services:
            logger.warning(f"Critical services detected: {critical_services}")
            
            # Send degradation instructions to orchestrator
            degradation_command = {
                "action": "initiate_graceful_degradation",
                "critical_services": critical_services,
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "reason": "Critical service failures detected"
            }
            
            self.shared_memory.set("orchestrator_degradation_command", degradation_command)
            
            # In a real implementation, you'd also:
            # 1. Send via message queue/event bus
            # 2. Make direct API call to orchestrator
            # 3. Update service registry
            logger.info("Graceful degradation command issued to orchestrator")

    def _append_to_history(self, snapshot: MonitoringSnapshot) -> List[Dict[str, Any]]:
        """Append snapshot to monitoring history."""
        history = self.shared_memory.get("monitoring_history", [])
        history.append(snapshot.dict())
        
        # Keep only last 100 snapshots
        if len(history) > 100:
            history = history[-100:]
        
        return history

    async def get_monitoring_status(self) -> Dict[str, Any]:
        """Get current monitoring status."""
        latest_snapshot = self.shared_memory.get("latest_monitoring_snapshot")
        
        if not latest_snapshot:
            return {"status": "no_data", "message": "No monitoring data available"}
        
        return {
            "status": "active" if self.is_running else "inactive",
            "last_scan": latest_snapshot.get("timestamp"),
            "overall_status": latest_snapshot.get("system_health", {}).get("overall_status", "unknown"),
            "services_monitored": len(latest_snapshot.get("system_health", {}).get("services", {})),
            "active_alerts": len(latest_snapshot.get("active_prometheus_alerts", [])),
            "configuration": self.config.dict()
        }

    async def configure_monitoring(self, config_data: Dict[str, Any]) -> Dict[str, Any]:
        """Configure monitoring settings."""
        try:
            # Update configuration
            new_config = self.config.copy(update=config_data)
            self.config = new_config
            
            # Store in shared memory
            self.shared_memory.set("monitoring_config", new_config.dict())
            
            return {
                "status": "success",
                "message": "Monitoring configuration updated",
                "configuration": new_config.dict()
            }
        except Exception as e:
            return {"status": "failed", "error": str(e)}

    # Self-monitoring metrics
    async def get_self_metrics(self) -> Dict[str, Any]:
        """Get monitoring agent's own metrics."""
        return {
            "scan_count": len(self.shared_memory.get("monitoring_history", [])),
            "last_scan_duration_ms": self.shared_memory.get("latest_monitoring_snapshot", {}).get("scan_duration_ms"),
            "is_running": self.is_running,
            "alert_count_24h": len(self.alert_history)
        }