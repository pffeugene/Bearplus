#!/usr/bin/env python3
"""Example usage of the monitoring agent."""
import asyncio
import sys
import os
from datetime import datetime, timezone

# Add project root to path
sys.path.insert(0, '/home/engine/project')

from app.agents.monitoring_agent import MonitoringAgent
from app.shared_memory.monitoring import MonitoringConfig, AlertPolicy, AlertSeverity
from app.shared_memory.memory import SharedMemory


async def demo_monitoring_agent():
    """Demonstrate monitoring agent functionality."""
    print("🚀 Starting Monitoring Agent Demo")
    print("=" * 50)
    
    # Initialize monitoring agent
    print("1. Initializing Monitoring Agent...")
    agent = MonitoringAgent()
    print(f"   ✅ Agent type: {agent.agent_type}")
    print(f"   ✅ Config loaded: scan_interval={agent.config.scan_interval_seconds}s")
    
    # Configure monitoring with custom settings
    print("\n2. Configuring monitoring settings...")
    custom_config = {
        "scan_interval_seconds": 10,  # Faster scans for demo
        "dry_run_mode": True,  # Don't actually send alerts
        "webhook_endpoints": {
            "slack": "https://hooks.slack.com/services/YOUR/SLACK/WEBHOOK"
        }
    }
    
    config_result = await agent.configure_monitoring(custom_config)
    print(f"   ✅ Config updated: {config_result['status']}")
    
    # Perform health scan
    print("\n3. Performing health scan...")
    scan_result = await agent.perform_health_scan()
    print(f"   ✅ Scan completed: {scan_result['status']}")
    
    # Handle scan result safely
    if scan_result.get('status') == 'success':
        print(f"   📊 Overall status: {scan_result.get('overall_status', 'unknown')}")
        print(f"   📈 Services monitored: {scan_result.get('services_monitored', 0)}")
        print(f"   ⏱️  Scan duration: {scan_result.get('scan_duration_ms', 0):.2f}ms")
    else:
        print(f"   ❌ Scan failed: {scan_result.get('error', 'Unknown error')}")
    
    # Get monitoring status
    print("\n4. Getting monitoring status...")
    status = await agent.get_monitoring_status()
    print(f"   ✅ Status retrieved: {status['status']}")
    
    # Get self-metrics
    print("\n5. Getting self-metrics...")
    metrics = await agent.get_self_metrics()
    print(f"   📊 Scan count: {metrics['scan_count']}")
    print(f"   🔄 Is running: {metrics['is_running']}")
    
    # Show shared memory state
    print("\n6. Checking shared memory...")
    shared_memory = SharedMemory()
    latest_snapshot = shared_memory.get("latest_monitoring_snapshot")
    if latest_snapshot:
        print(f"   ✅ Latest snapshot timestamp: {latest_snapshot.get('timestamp')}")
        system_health = latest_snapshot.get("system_health", {})
        print(f"   📊 Overall status: {system_health.get('overall_status')}")
        services = system_health.get("services", {})
        print(f"   🏥 Services: {list(services.keys())}")
    
    # Demonstrate graceful degradation
    print("\n7. Testing graceful degradation...")
    from app.shared_memory.monitoring import ServiceHealth, HealthStatus
    critical_service = ServiceHealth(
        service_name="critical_service",
        status=HealthStatus.CRITICAL,
        last_check=datetime.now(timezone.utc)
    )
    
    from app.shared_memory.monitoring import SystemHealth
    system_health = SystemHealth(
        overall_status=HealthStatus.CRITICAL,
        last_scan=datetime.now(timezone.utc),
        services={"critical_service": critical_service},
        metrics_summary={},
        active_alerts=[]
    )
    
    await agent._check_graceful_degradation(system_health)
    degradation_command = shared_memory.get("orchestrator_degradation_command")
    if degradation_command:
        print(f"   ⚠️  Degradation command issued: {degradation_command['action']}")
        print(f"   🚨 Critical services: {degradation_command['critical_services']}")
    
    print("\n✅ Monitoring Agent Demo Completed Successfully!")
    print("=" * 50)
    
    # Cleanup
    await agent.cleanup()


if __name__ == "__main__":
    asyncio.run(demo_monitoring_agent())