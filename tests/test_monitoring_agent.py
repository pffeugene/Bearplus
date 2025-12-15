"""Tests for monitoring agent."""
import pytest
import asyncio
from datetime import datetime, timezone, timedelta
from unittest.mock import AsyncMock, MagicMock, patch
from typing import Dict, Any

from app.agents.monitoring_agent import MonitoringAgent
from app.shared_memory.monitoring import (
    HealthStatus,
    AlertSeverity,
    AlertPolicy,
    ServiceHealth,
    SystemHealth,
    MonitoringConfig,
    AgentHeartbeat,
)


class TestMonitoringAgent:
    """Test cases for MonitoringAgent."""

    @pytest.fixture
    def monitoring_agent(self):
        """Create a monitoring agent for testing."""
        return MonitoringAgent()

    @pytest.fixture
    def sample_config(self):
        """Sample monitoring configuration."""
        return MonitoringConfig(
            scan_interval_seconds=30,
            prometheus_endpoint="http://localhost:9090",
            alert_policies=[
                AlertPolicy(
                    name="high_error_rate",
                    description="High error rate detected",
                    condition="error_rate > 0.05",
                    threshold=0.05,
                    severity=AlertSeverity.ERROR,
                    enabled=True,
                    channels=["slack"]
                )
            ],
            dry_run_mode=True  # Enable dry run for testing
        )

    def test_agent_initialization(self, monitoring_agent):
        """Test agent initialization."""
        assert monitoring_agent is not None
        assert not monitoring_agent.is_running
        assert monitoring_agent.scan_task is None
        assert monitoring_agent.config is not None
        assert monitoring_agent.alert_history == {}

    def test_load_config_default(self, monitoring_agent):
        """Test loading default configuration."""
        config = monitoring_agent._load_config()
        assert isinstance(config, MonitoringConfig)
        assert config.scan_interval_seconds == 30
        assert config.prometheus_endpoint == "http://localhost:9090"
        assert config.dry_run_mode is False

    @pytest.mark.asyncio
    async def test_execute_scan_action(self, monitoring_agent):
        """Test executing scan action."""
        with patch.object(monitoring_agent, 'perform_health_scan') as mock_scan:
            mock_scan.return_value = {"status": "success", "scan_duration_ms": 100}
            
            result = await monitoring_agent.execute({"action": "scan"})
            
            assert result["status"] == "success"
            mock_scan.assert_called_once()

    @pytest.mark.asyncio
    async def test_execute_start_action(self, monitoring_agent):
        """Test executing start monitoring action."""
        with patch.object(monitoring_agent, 'start_monitoring') as mock_start:
            mock_start.return_value = {"status": "started", "message": "Continuous monitoring activated"}
            
            result = await monitoring_agent.execute({"action": "start"})
            
            assert result["status"] == "started"
            mock_start.assert_called_once()

    @pytest.mark.asyncio
    async def test_execute_stop_action(self, monitoring_agent):
        """Test executing stop monitoring action."""
        with patch.object(monitoring_agent, 'stop_monitoring') as mock_stop:
            mock_stop.return_value = {"status": "stopped", "message": "Continuous monitoring deactivated"}
            
            result = await monitoring_agent.execute({"action": "stop"})
            
            assert result["status"] == "stopped"
            mock_stop.assert_called_once()

    @pytest.mark.asyncio
    async def test_start_stop_monitoring(self, monitoring_agent):
        """Test starting and stopping continuous monitoring."""
        # Start monitoring
        result = await monitoring_agent.start_monitoring()
        assert result["status"] == "started"
        assert monitoring_agent.is_running
        assert monitoring_agent.scan_task is not None
        
        # Stop monitoring
        result = await monitoring_agent.stop_monitoring()
        assert result["status"] == "stopped"
        assert not monitoring_agent.is_running
        assert monitoring_agent.scan_task is None

    @pytest.mark.asyncio
    async def test_periodic_scan(self, monitoring_agent):
        """Test periodic scanning functionality."""
        monitoring_agent.is_running = True
        
        with patch.object(monitoring_agent, 'perform_health_scan') as mock_scan:
            mock_scan.return_value = {"status": "success"}
            
            # Run periodic scan for a short time
            task = asyncio.create_task(monitoring_agent._periodic_scan())
            await asyncio.sleep(0.1)  # Let it run briefly
            task.cancel()
            
            try:
                await task
            except asyncio.CancelledError:
                pass
            
            # Scan should have been called at least once
            assert mock_scan.called

    @pytest.mark.asyncio
    async def test_perform_health_scan_success(self, monitoring_agent):
        """Test successful health scan."""
        with patch.object(monitoring_agent, '_scan_services') as mock_scan_services, \
             patch.object(monitoring_agent, '_scan_agent_heartbeats') as mock_scan_heartbeats, \
             patch.object(monitoring_agent, '_scan_prometheus_metrics') as mock_scan_metrics, \
             patch.object(monitoring_agent, '_analyze_logs') as mock_analyze_logs, \
             patch.object(monitoring_agent, '_check_prometheus_alerts') as mock_check_alerts, \
             patch.object(monitoring_agent, '_check_alerts') as mock_check_alerts_policy, \
             patch.object(monitoring_agent, '_check_graceful_degradation') as mock_check_degradation:
            
            # Mock return values
            mock_scan_services.return_value = {
                "api": ServiceHealth(
                    service_name="api",
                    status=HealthStatus.HEALTHY,
                    last_check=datetime.now(timezone.utc)
                )
            }
            mock_scan_heartbeats.return_value = []
            mock_scan_metrics.return_value = []
            mock_analyze_logs.return_value = {"errors": []}
            mock_check_alerts.return_value = []
            
            result = await monitoring_agent.perform_health_scan()
            
            assert result["status"] == "success"
            assert "scan_duration_ms" in result
            assert result["overall_status"] == "healthy"
            assert result["services_monitored"] == 1

    @pytest.mark.asyncio
    async def test_perform_health_scan_with_critical_service(self, monitoring_agent):
        """Test health scan with critical service."""
        with patch.object(monitoring_agent, '_scan_services') as mock_scan_services, \
             patch.object(monitoring_agent, '_scan_agent_heartbeats') as mock_scan_heartbeats, \
             patch.object(monitoring_agent, '_scan_prometheus_metrics') as mock_scan_metrics, \
             patch.object(monitoring_agent, '_analyze_logs') as mock_analyze_logs, \
             patch.object(monitoring_agent, '_check_prometheus_alerts') as mock_check_alerts, \
             patch.object(monitoring_agent, '_check_alerts') as mock_check_alerts_policy, \
             patch.object(monitoring_agent, '_check_graceful_degradation') as mock_check_degradation:
            
            # Mock return values with critical service
            mock_scan_services.return_value = {
                "api": ServiceHealth(
                    service_name="api",
                    status=HealthStatus.CRITICAL,
                    last_check=datetime.now(timezone.utc)
                )
            }
            mock_scan_heartbeats.return_value = []
            mock_scan_metrics.return_value = []
            mock_analyze_logs.return_value = {"errors": []}
            mock_check_alerts.return_value = []
            
            result = await monitoring_agent.perform_health_scan()
            
            assert result["status"] == "success"
            assert result["overall_status"] == "critical"

    @pytest.mark.asyncio
    async def test_scan_services(self, monitoring_agent):
        """Test service scanning."""
        services = await monitoring_agent._scan_services()
        
        assert "api" in services
        assert "database" in services
        assert "orchestrator" in services
        
        for service_name, service_health in services.items():
            assert isinstance(service_health, ServiceHealth)
            assert service_health.service_name == service_name
            assert service_health.status in [HealthStatus.HEALTHY, HealthStatus.DEGRADED, HealthStatus.CRITICAL, HealthStatus.UNKNOWN]

    @pytest.mark.asyncio
    async def test_check_api_health_success(self, monitoring_agent):
        """Test successful API health check."""
        with patch('httpx.AsyncClient') as mock_client:
            mock_response = MagicMock()
            mock_response.status_code = 200
            mock_response.json.return_value = {"status": "ok"}
            
            mock_async_client = AsyncMock()
            mock_async_client.get.return_value = mock_response
            mock_async_client.__aenter__.return_value = mock_async_client
            mock_async_client.__aexit__.return_value = None
            
            mock_client.return_value = mock_async_client
            
            health = await monitoring_agent._check_api_health()
            
            assert health.service_name == "api"
            assert health.status == HealthStatus.HEALTHY
            assert health.response_time_ms is not None
            assert "database" in health.dependencies

    @pytest.mark.asyncio
    async def test_check_api_health_failure(self, monitoring_agent):
        """Test failed API health check."""
        with patch('httpx.AsyncClient') as mock_client:
            mock_async_client = AsyncMock()
            mock_async_client.get.side_effect = Exception("Connection failed")
            mock_async_client.__aenter__.return_value = mock_async_client
            mock_async_client.__aexit__.return_value = None
            
            mock_client.return_value = mock_async_client
            
            health = await monitoring_agent._check_api_health()
            
            assert health.service_name == "api"
            assert health.status == HealthStatus.CRITICAL

    @pytest.mark.asyncio
    async def test_scan_agent_heartbeats(self, monitoring_agent):
        """Test agent heartbeat scanning."""
        # Set up sample agent runs in shared memory
        sample_runs = [
            {
                "agent_type": "agent_1",
                "status": "completed",
                "duration_ms": 1000,
                "completed_at": datetime.now(timezone.utc)
            },
            {
                "agent_type": "agent_1", 
                "status": "failed",
                "duration_ms": 500,
                "completed_at": datetime.now(timezone.utc)
            }
        ]
        
        monitoring_agent.shared_memory.set("agent_runs_history", sample_runs)
        
        heartbeats = await monitoring_agent._scan_agent_heartbeats()
        
        assert len(heartbeats) >= 1  # At least one agent heartbeat
        
        # Check that agent_1 has the expected stats
        agent_1_heartbeats = [hb for hb in heartbeats if hb.agent_type == "agent_1"]
        if agent_1_heartbeats:
            heartbeat = agent_1_heartbeats[0]
            assert heartbeat.execution_count_24h == 2
            assert heartbeat.error_count_24h == 1
            assert heartbeat.avg_execution_time_ms == 750  # (1000 + 500) / 2
            assert heartbeat.status == HealthStatus.DEGRADED  # 50% error rate

    @pytest.mark.asyncio
    async def test_scan_prometheus_metrics(self, monitoring_agent):
        """Test Prometheus metrics scanning."""
        with patch('httpx.AsyncClient') as mock_client:
            mock_response = MagicMock()
            mock_response.status_code = 200
            mock_response.json.return_value = {
                "status": "success",
                "data": {
                    "result": [
                        {
                            "metric": {"job": "api", "instance": "localhost:8000"},
                            "value": [1640995200, "1"]
                        }
                    ]
                }
            }
            
            mock_async_client = AsyncMock()
            mock_async_client.get.return_value = mock_response
            mock_async_client.__aenter__.return_value = mock_async_client
            mock_async_client.__aexit__.return_value = None
            
            mock_client.return_value = mock_async_client
            
            metrics = await monitoring_agent._scan_prometheus_metrics()
            
            assert len(metrics) >= 1
            metric = metrics[0]
            assert metric.name == "up"
            assert metric.value == 1.0

    @pytest.mark.asyncio
    async def test_analyze_logs(self, monitoring_agent):
        """Test log analysis."""
        log_analysis = await monitoring_agent._analyze_logs()
        
        assert "errors" in log_analysis
        assert "warnings" in log_analysis
        assert "patterns" in log_analysis
        assert "last_analysis" in log_analysis

    @pytest.mark.asyncio
    async def test_check_prometheus_alerts(self, monitoring_agent):
        """Test Prometheus alerts checking."""
        with patch('httpx.AsyncClient') as mock_client:
            mock_response = MagicMock()
            mock_response.status_code = 200
            mock_response.json.return_value = {
                "status": "success",
                "data": {
                    "alerts": [
                        {
                            "labels": {"alertname": "HighErrorRate", "severity": "critical"},
                            "state": "firing",
                            "annotations": {"description": "Error rate is too high"},
                            "activeAt": "2023-01-01T00:00:00Z"
                        }
                    ]
                }
            }
            
            mock_async_client = AsyncMock()
            mock_async_client.get.return_value = mock_response
            mock_async_client.__aenter__.return_value = mock_async_client
            mock_async_client.__aexit__.return_value = None
            
            mock_client.return_value = mock_async_client
            
            alerts = await monitoring_agent._check_prometheus_alerts()
            
            assert len(alerts) >= 1
            alert = alerts[0]
            assert alert["alertname"] == "HighErrorRate"
            assert alert["severity"] == "critical"
            assert alert["status"] == "firing"

    def test_create_system_health(self, monitoring_agent):
        """Test system health creation."""
        services = {
            "api": ServiceHealth(
                service_name="api",
                status=HealthStatus.HEALTHY,
                last_check=datetime.now(timezone.utc)
            ),
            "database": ServiceHealth(
                service_name="database",
                status=HealthStatus.CRITICAL,
                last_check=datetime.now(timezone.utc)
            )
        }
        
        metrics = []
        log_analysis = {"errors": []}
        alerts = []
        
        system_health = monitoring_agent._create_system_health(services, metrics, log_analysis, alerts)
        
        assert system_health.overall_status == HealthStatus.CRITICAL  # Due to critical database
        assert "api" in system_health.services
        assert "database" in system_health.services
        assert system_health.metrics_summary["services_down"] == 1
        assert system_health.metrics_summary["services_degraded"] == 0

    @pytest.mark.asyncio
    async def test_check_alerts(self, monitoring_agent, sample_config):
        """Test alert checking functionality."""
        monitoring_agent.config = sample_config
        
        system_health = SystemHealth(
            overall_status=HealthStatus.DEGRADED,
            last_scan=datetime.now(timezone.utc),
            services={},
            metrics_summary={},
            active_alerts=[]
        )
        
        # Create a snapshot with high error rate
        heartbeats = [
            AgentHeartbeat(
                agent_name="test_agent",
                agent_type="test",
                status=HealthStatus.DEGRADED,
                last_heartbeat=datetime.now(timezone.utc),
                execution_count_24h=100,
                error_count_24h=10  # 10% error rate, above threshold
            )
        ]
        
        snapshot = MagicMock()
        snapshot.agent_heartbeats = heartbeats
        
        with patch.object(monitoring_agent, '_trigger_alert') as mock_trigger:
            await monitoring_agent._check_alerts(system_health, snapshot)
            
            # Should trigger alert for high error rate
            mock_trigger.assert_called_once()

    def test_evaluate_alert_condition_error_rate(self, monitoring_agent, sample_config):
        """Test alert condition evaluation for error rate."""
        policy = sample_config.alert_policies[0]
        
        system_health = SystemHealth(
            overall_status=HealthStatus.DEGRADED,
            last_scan=datetime.now(timezone.utc),
            services={},
            metrics_summary={},
            active_alerts=[]
        )
        
        heartbeats = [
            AgentHeartbeat(
                agent_name="test_agent",
                agent_type="test",
                status=HealthStatus.DEGRADED,
                last_heartbeat=datetime.now(timezone.utc),
                execution_count_24h=100,
                error_count_24h=10  # 10% error rate, above 5% threshold
            )
        ]
        
        snapshot = MagicMock()
        snapshot.agent_heartbeats = heartbeats
        
        result = monitoring_agent._evaluate_alert_condition(policy, system_health, snapshot)
        assert result is True  # Should trigger alert
        
        # Test with low error rate
        heartbeats[0].error_count_24h = 2  # 2% error rate, below threshold
        result = monitoring_agent._evaluate_alert_condition(policy, system_health, snapshot)
        assert result is False  # Should not trigger alert

    def test_evaluate_alert_condition_services_down(self, monitoring_agent):
        """Test alert condition evaluation for services down."""
        policy = AlertPolicy(
            name="services_down",
            description="Multiple services down",
            condition="services_down > 1",
            threshold=1,
            severity=AlertSeverity.CRITICAL,
            enabled=True
        )
        
        services = {
            "api": ServiceHealth(
                service_name="api",
                status=HealthStatus.CRITICAL,
                last_check=datetime.now(timezone.utc)
            ),
            "database": ServiceHealth(
                service_name="database",
                status=HealthStatus.CRITICAL,
                last_check=datetime.now(timezone.utc)
            )
        }
        
        system_health = SystemHealth(
            overall_status=HealthStatus.CRITICAL,
            last_scan=datetime.now(timezone.utc),
            services=services,
            metrics_summary={},
            active_alerts=[]
        )
        
        snapshot = MagicMock()
        snapshot.agent_heartbeats = []
        
        result = monitoring_agent._evaluate_alert_condition(policy, system_health, snapshot)
        assert result is True  # Should trigger alert for 2 critical services

    @pytest.mark.asyncio
    async def test_trigger_alert_dry_run(self, monitoring_agent, sample_config):
        """Test alert triggering in dry run mode."""
        monitoring_agent.config = sample_config
        
        policy = sample_config.alert_policies[0]
        system_health = SystemHealth(
            overall_status=HealthStatus.DEGRADED,
            last_scan=datetime.now(timezone.utc),
            services={},
            metrics_summary={},
            active_alerts=[]
        )
        
        snapshot = MagicMock()
        snapshot.agent_heartbeats = []
        
        with patch.object(monitoring_agent, '_send_webhook_alert') as mock_send_webhook:
            await monitoring_agent._trigger_alert(policy, system_health, snapshot)
            
            # Should not send webhook in dry run mode
            mock_send_webhook.assert_not_called()

    @pytest.mark.asyncio
    async def test_check_graceful_degradation(self, monitoring_agent):
        """Test graceful degradation checking."""
        services = {
            "api": ServiceHealth(
                service_name="api",
                status=HealthStatus.CRITICAL,
                last_check=datetime.now(timezone.utc)
            ),
            "database": ServiceHealth(
                service_name="database",
                status=HealthStatus.CRITICAL,
                last_check=datetime.now(timezone.utc)
            )
        }
        
        system_health = SystemHealth(
            overall_status=HealthStatus.CRITICAL,
            last_scan=datetime.now(timezone.utc),
            services=services,
            metrics_summary={},
            active_alerts=[]
        )
        
        with patch.object(monitoring_agent.shared_memory, 'set') as mock_set:
            await monitoring_agent._check_graceful_degradation(system_health)
            
            # Should set degradation command in shared memory
            mock_set.assert_called_once_with(
                "orchestrator_degradation_command",
                {
                    "action": "initiate_graceful_degradation",
                    "critical_services": ["api", "database"],
                    "timestamp": monitoring_agent.shared_memory.get("orchestrator_degradation_command")["timestamp"],
                    "reason": "Critical service failures detected"
                }
            )

    @pytest.mark.asyncio
    async def test_get_monitoring_status(self, monitoring_agent):
        """Test getting monitoring status."""
        # Test with no data
        status = await monitoring_agent.get_monitoring_status()
        assert status["status"] == "no_data"
        
        # Test with sample data
        sample_snapshot = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "system_health": {
                "overall_status": "healthy",
                "services": {}
            },
            "active_prometheus_alerts": []
        }
        
        monitoring_agent.shared_memory.set("latest_monitoring_snapshot", sample_snapshot)
        
        status = await monitoring_agent.get_monitoring_status()
        assert "status" in status
        assert "configuration" in status

    @pytest.mark.asyncio
    async def test_configure_monitoring(self, monitoring_agent):
        """Test configuring monitoring."""
        config_update = {
            "scan_interval_seconds": 60,
            "dry_run_mode": True,
            "prometheus_endpoint": "http://prometheus:9090"
        }
        
        result = await monitoring_agent.configure_monitoring(config_update)
        
        assert result["status"] == "success"
        assert monitoring_agent.config.scan_interval_seconds == 60
        assert monitoring_agent.config.dry_run_mode is True
        assert monitoring_agent.config.prometheus_endpoint == "http://prometheus:9090"

    @pytest.mark.asyncio
    async def test_get_self_metrics(self, monitoring_agent):
        """Test getting monitoring agent self-metrics."""
        # Set up sample data
        monitoring_agent.shared_memory.set("monitoring_history", [1, 2, 3, 4, 5])
        sample_snapshot = {"scan_duration_ms": 150.0}
        monitoring_agent.shared_memory.set("latest_monitoring_snapshot", sample_snapshot)
        monitoring_agent.is_running = True
        monitoring_agent.alert_history = {"alert1": datetime.now(timezone.utc)}
        
        metrics = await monitoring_agent.get_self_metrics()
        
        assert metrics["scan_count"] == 5
        assert metrics["last_scan_duration_ms"] == 150.0
        assert metrics["is_running"] is True
        assert metrics["alert_count_24h"] == 1


class TestMonitoringRoutes:
    """Test cases for monitoring API routes."""

    @pytest.mark.asyncio
    async def test_get_monitoring_status_route(self, client):
        """Test GET /agents/monitoring/status endpoint."""
        response = client.get("/agents/monitoring/status")
        
        assert response.status_code == 200
        data = response.json()
        assert "success" in data
        assert "data" in data
        assert "timestamp" in data

    @pytest.mark.asyncio
    async def test_manual_scan_route(self, client):
        """Test POST /agents/monitoring/scan endpoint."""
        response = client.post("/agents/monitoring/scan")
        
        assert response.status_code == 200
        data = response.json()
        assert "success" in data
        assert "data" in data
        assert "message" in data

    @pytest.mark.asyncio
    async def test_start_monitoring_route(self, client):
        """Test POST /agents/monitoring/start endpoint."""
        response = client.post("/agents/monitoring/start")
        
        assert response.status_code == 200
        data = response.json()
        assert "success" in data
        assert "data" in data

    @pytest.mark.asyncio
    async def test_stop_monitoring_route(self, client):
        """Test POST /agents/monitoring/stop endpoint."""
        response = client.post("/agents/monitoring/stop")
        
        assert response.status_code == 200
        data = response.json()
        assert "success" in data
        assert "data" in data

    @pytest.mark.asyncio
    async def test_get_agent_health_route(self, client):
        """Test GET /agents/monitoring/agents endpoint."""
        response = client.get("/agents/monitoring/agents")
        
        assert response.status_code == 200
        data = response.json()
        assert "success" in data
        assert "data" in data
        assert "agents" in data["data"]

    @pytest.mark.asyncio
    async def test_get_service_health_route(self, client):
        """Test GET /agents/monitoring/services endpoint."""
        response = client.get("/agents/monitoring/services")
        
        assert response.status_code == 200
        data = response.json()
        assert "success" in data
        assert "data" in data
        assert "services" in data["data"]

    @pytest.mark.asyncio
    async def test_get_alerts_route(self, client):
        """Test GET /agents/monitoring/alerts endpoint."""
        response = client.get("/agents/monitoring/alerts")
        
        assert response.status_code == 200
        data = response.json()
        assert "success" in data
        assert "data" in data
        assert "alerts" in data["data"]

    @pytest.mark.asyncio
    async def test_prometheus_metrics_route(self, client):
        """Test GET /agents/monitoring/prometheus/metrics endpoint."""
        response = client.get("/agents/monitoring/prometheus/metrics")
        
        assert response.status_code == 200
        assert response.headers["content-type"] == "text/plain; version=0.0.4; charset=utf-8"
        
        # Check that it contains Prometheus metrics
        metrics_text = response.text
        assert "# HELP" in metrics_text or "# TYPE" in metrics_text

    @pytest.mark.asyncio
    async def test_monitoring_health_route(self, client):
        """Test GET /agents/monitoring/health endpoint."""
        response = client.get("/agents/monitoring/health")
        
        assert response.status_code == 200
        data = response.json()
        assert "success" in data
        assert "status" in data
        assert "message" in data