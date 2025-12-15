"""Prometheus metrics."""
from prometheus_client import Counter, Gauge, Histogram

# Request metrics
request_count = Counter(
    "request_count",
    "Total request count",
    ["method", "endpoint", "status"],
)

request_duration = Histogram(
    "request_duration_seconds",
    "Request duration in seconds",
    ["method", "endpoint"],
)

# Agent metrics
agent_execution_count = Counter(
    "agent_execution_count",
    "Total agent executions",
    ["agent_type", "status"],
)

agent_execution_duration = Histogram(
    "agent_execution_duration_seconds",
    "Agent execution duration",
    ["agent_type"],
)

# Project metrics
projects_total = Gauge(
    "projects_total",
    "Total number of projects",
)

projects_by_status = Gauge(
    "projects_by_status",
    "Projects by status",
    ["status"],
)

# Database metrics
db_connection_pool_size = Gauge(
    "db_connection_pool_size",
    "Database connection pool size",
)

# Monitoring metrics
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
    ["severity", "policy_name"],
)

monitoring_services_health = Gauge(
    "monitoring_services_health",
    "Number of services by health status",
    ["status"],  # healthy, degraded, critical, unknown
)

monitoring_agents_health = Gauge(
    "monitoring_agents_health",
    "Number of agents by health status", 
    ["status"],  # healthy, degraded, critical, unknown
)

monitoring_error_rate = Gauge(
    "monitoring_error_rate",
    "Current system error rate",
    ["component"],  # api, database, orchestrator, etc.
)

monitoring_uptime_percentage = Gauge(
    "monitoring_uptime_percentage",
    "Service uptime percentage",
    ["service_name"],
)
