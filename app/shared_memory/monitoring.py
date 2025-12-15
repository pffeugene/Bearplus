"""Monitoring data models for SharedMemory."""
from datetime import datetime, timezone
from typing import Dict, List, Optional, Any, Literal
from enum import Enum
from pydantic import BaseModel, Field


class HealthStatus(str, Enum):
    """Health status enum."""
    HEALTHY = "healthy"
    DEGRADED = "degraded"
    CRITICAL = "critical"
    UNKNOWN = "unknown"


class AlertSeverity(str, Enum):
    """Alert severity levels."""
    INFO = "info"
    WARNING = "warning"
    ERROR = "error"
    CRITICAL = "critical"


class AlertPolicy(BaseModel):
    """Alert policy configuration."""
    name: str
    description: str
    condition: str  # e.g., "error_rate > 0.05"
    threshold: float
    duration_seconds: int = 60
    severity: AlertSeverity
    enabled: bool = True
    channels: List[str] = Field(default_factory=list)  # e.g., ["slack", "email"]


class ServiceHealth(BaseModel):
    """Service health information."""
    service_name: str
    status: HealthStatus
    last_check: datetime
    response_time_ms: Optional[float] = None
    error_rate: Optional[float] = None
    uptime_percentage: Optional[float] = None
    dependencies: List[str] = Field(default_factory=list)
    metadata: Dict[str, Any] = Field(default_factory=dict)


class SystemHealth(BaseModel):
    """Overall system health summary."""
    overall_status: HealthStatus
    last_scan: datetime
    services: Dict[str, ServiceHealth]
    metrics_summary: Dict[str, Any] = Field(default_factory=dict)
    active_alerts: List[Dict[str, Any]] = Field(default_factory=list)
    error_budget_remaining: Optional[float] = None


class AgentHeartbeat(BaseModel):
    """Agent heartbeat information."""
    agent_name: str
    agent_type: str
    status: HealthStatus
    last_heartbeat: datetime
    execution_count_24h: int = 0
    error_count_24h: int = 0
    avg_execution_time_ms: Optional[float] = None
    current_load: int = 0  # 0-100
    metadata: Dict[str, Any] = Field(default_factory=dict)


class PrometheusMetric(BaseModel):
    """Prometheus metric information."""
    name: str
    value: float
    timestamp: datetime
    labels: Dict[str, str] = Field(default_factory=dict)


class MonitoringSnapshot(BaseModel):
    """Complete monitoring snapshot."""
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    system_health: SystemHealth
    agent_heartbeats: List[AgentHeartbeat] = Field(default_factory=list)
    prometheus_metrics: List[PrometheusMetric] = Field(default_factory=list)
    recent_logs: List[Dict[str, Any]] = Field(default_factory=list)
    active_prometheus_alerts: List[Dict[str, Any]] = Field(default_factory=list)
    scan_duration_ms: Optional[float] = None


class MonitoringConfig(BaseModel):
    """Monitoring configuration."""
    scan_interval_seconds: int = 30
    prometheus_endpoint: str = "http://localhost:9090"
    log_directory: str = "/var/log"
    alert_policies: List[AlertPolicy] = Field(default_factory=list)
    grace_period_seconds: int = 120
    dry_run_mode: bool = False
    webhook_endpoints: Dict[str, str] = Field(default_factory=dict)  # channel -> URL