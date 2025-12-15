# Monitoring Agent

The Monitoring Agent is a comprehensive system for aggregating metrics, performing health checks, and triggering alerts across MetaDevDroid services.

## Features

### 🏥 Health Monitoring
- **Service Health Checks**: Monitors API, database, orchestrator, and custom services
- **Agent Heartbeats**: Tracks agent execution metrics, error rates, and performance
- **Real-time Status**: Provides current system health status with response times and dependencies

### 📊 Metrics Collection
- **Prometheus Integration**: Pulls metrics from Prometheus endpoints
- **Custom Metrics**: Tracks monitoring agent-specific metrics (scan duration, alert counts)
- **Log Analysis**: Analyzes structured logs for error patterns and warnings

### 🚨 Alerting System
- **Configurable Policies**: Define custom alert conditions with thresholds and severity levels
- **Multi-channel Alerts**: Supports Slack, email, and webhook integrations
- **Dry Run Mode**: Test alerting without sending actual notifications
- **Alert History**: Prevents alert spam with configurable cooldown periods

### 🔄 Graceful Degradation
- **Orchestrator Integration**: Sends degradation commands when critical services fail
- **Intelligent Downgrade**: Automatically reduces workload and disables non-critical agents
- **Recovery Detection**: Monitors for service recovery and restoration of normal operations

### 🌐 API Endpoints

#### Health & Status
- `GET /agents/monitoring/status` - Current monitoring status and health overview
- `GET /agents/monitoring/health` - Health check for the monitoring system itself
- `GET /agents/monitoring/metrics` - Current monitoring metrics
- `GET /agents/monitoring/history` - Historical monitoring snapshots

#### Control Operations
- `POST /agents/monitoring/scan` - Trigger manual health scan
- `POST /agents/monitoring/start` - Start continuous monitoring
- `POST /agents/monitoring/stop` - Stop continuous monitoring

#### Component Health
- `GET /agents/monitoring/agents` - Individual agent health status
- `GET /agents/monitoring/services` - Service health details
- `GET /agents/monitoring/alerts` - Active alerts and notifications

#### Configuration
- `GET /agents/monitoring/config` - Current monitoring configuration
- `PUT /agents/monitoring/config` - Update monitoring configuration

#### Prometheus
- `GET /agents/monitoring/prometheus/metrics` - Prometheus metrics endpoint

## Configuration

### Environment Variables
```bash
# Monitoring
PROMETHEUS_ENDPOINT=http://localhost:9090
MONITORING_SCAN_INTERVAL=30
MONITORING_DRY_RUN=false
MONITORING_WEBHOOK_SLACK=https://hooks.slack.com/services/YOUR/SLACK/WEBHOOK
MONITORING_WEBHOOK_EMAIL=https://your-email-webhook.com
```

### Alert Policies
Configure custom alert policies in the monitoring configuration:

```python
{
    "alert_policies": [
        {
            "name": "high_error_rate",
            "description": "High error rate detected in agents",
            "condition": "error_rate > 0.05",
            "threshold": 0.05,
            "severity": "warning",
            "duration_seconds": 60,
            "enabled": true,
            "channels": ["slack", "email"]
        },
        {
            "name": "services_down",
            "description": "Critical services are down",
            "condition": "services_down > 1",
            "threshold": 1,
            "severity": "critical",
            "duration_seconds": 30,
            "enabled": true,
            "channels": ["slack", "email"]
        }
    ]
}
```

### Webhook Configuration
```python
{
    "webhook_endpoints": {
        "slack": "https://hooks.slack.com/services/YOUR/SLACK/WEBHOOK",
        "email": "https://your-email-service.com/webhook",
        "teams": "https://your-teams-webhook.com"
    }
}
```

## Usage

### Starting the Monitoring Agent

#### Via API
```bash
# Start continuous monitoring
curl -X POST http://localhost:8000/agents/monitoring/start

# Trigger manual scan
curl -X POST http://localhost:8000/agents/monitoring/scan

# Check status
curl http://localhost:8000/agents/monitoring/status
```

#### Via Orchestrator
```python
from app.orchestrator.orchestrator import Orchestrator
from sqlalchemy.ext.asyncio import AsyncSession

# Execute monitoring agent
orchestrator = Orchestrator(session)
result = await orchestrator.execute_agent(
    project_id=1,
    agent_type="monitoring",
    context={"action": "start"}
)
```

#### Direct Agent Usage
```python
from app.agents.monitoring_agent import MonitoringAgent

# Initialize and run
agent = MonitoringAgent()
result = await agent.execute({"action": "scan"})

# Configure monitoring
config = {
    "scan_interval_seconds": 60,
    "dry_run_mode": True,
    "alert_policies": [...],
    "webhook_endpoints": {...}
}
await agent.configure_monitoring(config)
```

### Monitoring Data Model

#### Health Status Levels
- `HEALTHY`: All systems operational
- `DEGRADED`: Some issues detected, functionality reduced
- `CRITICAL`: Major failures, immediate attention required
- `UNKNOWN`: Status cannot be determined

#### Service Health Object
```python
{
    "service_name": "api",
    "status": "healthy",
    "last_check": "2023-12-15T20:30:00Z",
    "response_time_ms": 45.2,
    "error_rate": 0.02,
    "uptime_percentage": 99.9,
    "dependencies": ["database"],
    "metadata": {}
}
```

#### Agent Heartbeat Object
```python
{
    "agent_name": "agent_1",
    "agent_type": "agent_1",
    "status": "healthy",
    "last_heartbeat": "2023-12-15T20:30:00Z",
    "execution_count_24h": 150,
    "error_count_24h": 3,
    "error_rate": 0.02,
    "avg_execution_time_ms": 1250.5,
    "current_load": 65,
    "metadata": {}
}
```

#### System Health Summary
```python
{
    "overall_status": "healthy",
    "last_scan": "2023-12-15T20:30:00Z",
    "services": {
        "api": {...},
        "database": {...},
        "orchestrator": {...}
    },
    "metrics_summary": {
        "total_metrics": 45,
        "services_down": 0,
        "services_degraded": 1,
        "log_errors": 2,
        "active_alerts": 0
    },
    "active_alerts": [],
    "error_budget_remaining": 95.0
}
```

## Integration Points

### SharedMemory Integration
The monitoring agent uses SharedMemory for:
- **Configuration Storage**: `monitoring_config`
- **Latest Snapshot**: `latest_monitoring_snapshot`
- **Historical Data**: `monitoring_history` (last 100 snapshots)
- **Agent Runs**: `agent_runs_history`
- **Degradation Commands**: `orchestrator_degradation_command`

### Orchestrator Integration
When critical services fail, the monitoring agent:
1. Creates degradation command in SharedMemory
2. Orchestrator detects and processes commands
3. Executes graceful degradation strategies
4. Monitors for recovery

### Prometheus Integration
- **Metrics Scraping**: Queries Prometheus for system metrics
- **Alert Monitoring**: Checks for active Prometheus alerts
- **Self-Metrics**: Exposes monitoring agent metrics via Prometheus

## Testing

Run the monitoring agent tests:
```bash
source venv/bin/activate
python -m pytest tests/test_monitoring_agent.py -v
```

Run the demo:
```bash
source venv/bin/activate
python example_monitoring_usage.py
```

## Architecture

```
┌─────────────────┐    ┌──────────────────┐    ┌─────────────────┐
│   Monitoring    │    │    SharedMemory  │    │  Orchestrator   │
│     Agent       │◄──►│                  │◄──►│                 │
│                 │    │                  │    │                 │
│ • Health Checks │    │ • Config         │    │ • Degradation   │
│ • Alerting      │    │ • Snapshots      │    │ • Agent Mgmt    │
│ • Metrics       │    │ • History        │    │ • Recovery      │
└─────────────────┘    └──────────────────┘    └─────────────────┘
         │                       │                       │
         ▼                       ▼                       ▼
┌─────────────────┐    ┌──────────────────┐    ┌─────────────────┐
│   Prometheus    │    │   REST API       │    │  Web Hooks      │
│                 │    │                  │    │                 │
│ • Metrics       │    │ • Status         │    │ • Slack         │
│ • Alerts        │    │ • Control        │    │ • Email         │
│ • Self-Metrics  │    │ • Config         │    │ • Custom        │
└─────────────────┘    └──────────────────┘    └─────────────────┘
```

## Best Practices

### Alert Management
1. **Use Dry Run Mode**: Test policies before enabling
2. **Set Appropriate Thresholds**: Avoid alert fatigue
3. **Configure Cooldown Periods**: Prevent spam
4. **Monitor Alert Effectiveness**: Track resolution times

### Health Checks
1. **Check Dependencies**: Ensure service dependencies are tracked
2. **Monitor Response Times**: Track performance trends
3. **Set Realistic Timeouts**: Don't cause cascading failures
4. **Implement Graceful Degradation**: Prepare for failures

### Performance
1. **Optimize Scan Intervals**: Balance accuracy vs. overhead
2. **Limit History**: Keep only necessary historical data
3. **Batch Operations**: Group related health checks
4. **Use Async Operations**: Prevent blocking operations

## Troubleshooting

### Common Issues

#### High Scan Duration
- **Cause**: Slow service responses or network issues
- **Solution**: Optimize service health checks or increase timeouts

#### Alert Flooding
- **Cause**: Low thresholds or missing cooldown periods
- **Solution**: Adjust thresholds and add cooldown periods

#### Graceful Degradation Not Working
- **Cause**: Orchestrator not processing commands
- **Solution**: Check orchestrator integration and command processing

#### Prometheus Connection Issues
- **Cause**: Prometheus endpoint unreachable
- **Solution**: Verify Prometheus URL and network connectivity

### Debug Mode
Enable debug logging:
```python
config = {
    "debug": True,
    "dry_run_mode": True
}
await agent.configure_monitoring(config)
```