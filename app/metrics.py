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
