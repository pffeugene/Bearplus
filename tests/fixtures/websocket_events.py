"""
Custom fixtures for WebSocket events and project payloads
"""
import pytest
import asyncio
import json
from typing import Dict, Any, List
from datetime import datetime, timedelta


class WebSocketEventFactory:
    """Factory for creating WebSocket events for testing"""

    @staticmethod
    def create_agent_status_event(agent_id: str, old_status: str, new_status: str, 
                                source: str = "orchestrator") -> Dict[str, Any]:
        """Create an agent status change event"""
        return {
            "type": "agent_status_change",
            "timestamp": datetime.utcnow().isoformat() + "Z",
            "data": {
                "agent_id": agent_id,
                "old_status": old_status,
                "new_status": new_status,
                "message": f"Agent {agent_id} status changed from {old_status} to {new_status}"
            },
            "source": source
        }

    @staticmethod
    def create_workflow_event(workflow_id: str, execution_id: str, status: str,
                            steps_completed: int = 0, steps_failed: int = 0,
                            source: str = "orchestrator") -> Dict[str, Any]:
        """Create a workflow execution event"""
        return {
            "type": "workflow_execution",
            "timestamp": datetime.utcnow().isoformat() + "Z",
            "data": {
                "workflow_id": workflow_id,
                "execution_id": execution_id,
                "status": status,
                "steps_completed": steps_completed,
                "steps_failed": steps_failed,
                "execution_time": 1.23 if status == "completed" else None
            },
            "source": source
        }

    @staticmethod
    def create_memory_event(store_name: str, key: str, action: str,
                          value: Any = None, namespace: str = "default",
                          source: str = "sharedmemory") -> Dict[str, Any]:
        """Create a memory operation event"""
        event_data = {
            "store_name": store_name,
            "key": key,
            "action": action,
            "namespace": namespace
        }
        
        if value is not None:
            event_data["value_preview"] = str(value)[:100] + "..." if len(str(value)) > 100 else str(value)
        
        return {
            "type": "memory_operation",
            "timestamp": datetime.utcnow().isoformat() + "Z",
            "data": event_data,
            "source": source
        }

    @staticmethod
    def create_error_event(error_type: str, message: str, details: Dict[str, Any] = None,
                         source: str = "system") -> Dict[str, Any]:
        """Create an error event"""
        return {
            "type": "error",
            "timestamp": datetime.utcnow().isoformat() + "Z",
            "data": {
                "error_type": error_type,
                "message": message,
                "details": details or {},
                "severity": "error"
            },
            "source": source
        }

    @staticmethod
    def create_heartbeat_event(source: str = "system") -> Dict[str, Any]:
        """Create a heartbeat event"""
        return {
            "type": "heartbeat",
            "timestamp": datetime.utcnow().isoformat() + "Z",
            "data": {
                "status": "alive",
                "uptime": 123.45,
                "active_agents": 3,
                "running_workflows": 1
            },
            "source": source
        }

    @staticmethod
    def create_metric_event(metric_name: str, value: float, unit: str = "count",
                          tags: Dict[str, str] = None,
                          source: str = "monitoring") -> Dict[str, Any]:
        """Create a metric event"""
        return {
            "type": "metric",
            "timestamp": datetime.utcnow().isoformat() + "Z",
            "data": {
                "metric_name": metric_name,
                "value": value,
                "unit": unit,
                "tags": tags or {}
            },
            "source": source
        }


class ProjectPayloadFactory:
    """Factory for creating sample project payloads"""

    @staticmethod
    def create_data_analysis_payload(dataset_name: str = "sales_data",
                                   metrics: List[str] = None,
                                   timeframe: str = "last_quarter") -> Dict[str, Any]:
        """Create a data analysis payload"""
        return {
            "type": "data_analysis",
            "dataset": {
                "name": dataset_name,
                "source": "database",
                "format": "tabular",
                "size": "large"
            },
            "analysis_config": {
                "metrics": metrics or ["revenue", "units_sold", "profit_margin", "conversion_rate"],
                "timeframe": timeframe,
                "group_by": ["region", "product_category"],
                "aggregations": ["sum", "average", "median"],
                "output_format": "report"
            },
            "requirements": {
                "insights_needed": True,
                "trends_analysis": True,
                "anomaly_detection": False,
                "predictive_modeling": False
            }
        }

    @staticmethod
    def create_content_generation_payload(prompt: str, content_type: str = "report",
                                        tone: str = "professional",
                                        length: str = "medium") -> Dict[str, Any]:
        """Create a content generation payload"""
        return {
            "type": "text_generation",
            "prompt": prompt,
            "generation_config": {
                "content_type": content_type,  # report, article, summary, email
                "tone": tone,  # professional, casual, technical, creative
                "length": length,  # short, medium, long
                "language": "en",
                "style": "formal",
                "audience": "business_stakeholders"
            },
            "constraints": {
                "max_length": 2000 if length == "medium" else 500 if length == "short" else 5000,
                "avoid_topics": ["politics", "controversial_subjects"],
                "required_keywords": [],
                "exclude_jargon": False
            },
            "output": {
                "format": "markdown",
                "include_toc": True,
                "include_references": False
            }
        }

    @staticmethod
    def create_data_validation_payload(data: Any, schema: Dict[str, Any] = None,
                                     validation_level: str = "strict") -> Dict[str, Any]:
        """Create a data validation payload"""
        return {
            "type": "data_validation",
            "data": data,
            "validation_config": {
                "level": validation_level,  # strict, moderate, lenient
                "schema": schema or {
                    "type": "object",
                    "properties": {
                        "id": {"type": "number"},
                        "name": {"type": "string"},
                        "email": {"type": "string", "format": "email"}
                    },
                    "required": ["id", "name", "email"]
                },
                "rules": [
                    "not_null",
                    "unique_ids",
                    "valid_email_format"
                ]
            },
            "output": {
                "include_suggestions": True,
                "include_repair_suggestions": True,
                "detailed_report": True
            }
        }

    @staticmethod
    def create_multi_agent_workflow_payload(workflow_type: str = "content_pipeline") -> Dict[str, Any]:
        """Create a complete multi-agent workflow payload"""
        base_payload = {
            "workflow_id": f"{workflow_type}_workflow",
            "name": f"{workflow_type.replace('_', ' ').title()} Workflow",
            "description": "Multi-agent workflow for content processing and analysis",
            "entry_point": "analyze",
            "initial_data": {
                "input_source": "user_input",
                "processing_mode": "comprehensive",
                "output_requirements": {
                    "format": "report",
                    "quality": "high",
                    "target_audience": "technical"
                }
            }
        }

        if workflow_type == "content_pipeline":
            base_payload["steps"] = [
                {
                    "id": "analyze",
                    "agent_type": "analysis",
                    "action": "analyze_data",
                    "dependencies": [],
                    "config": {
                        "analysis_type": "content_analysis",
                        "depth": "comprehensive"
                    }
                },
                {
                    "id": "generate",
                    "agent_type": "generation",
                    "action": "generate_text",
                    "dependencies": ["analyze"],
                    "config": {
                        "content_type": "report",
                        "tone": "professional",
                        "length": "medium"
                    }
                },
                {
                    "id": "validate",
                    "agent_type": "validation",
                    "action": "validate_data",
                    "dependencies": ["generate"],
                    "config": {
                        "validation_level": "strict",
                        "include_repair_suggestions": True
                    }
                }
            ]
        elif workflow_type == "data_processing":
            base_payload["steps"] = [
                {
                    "id": "validate",
                    "agent_type": "validation",
                    "action": "validate_schema",
                    "dependencies": [],
                    "config": {"strict_mode": True}
                },
                {
                    "id": "analyze",
                    "agent_type": "analysis",
                    "action": "analyze_data",
                    "dependencies": ["validate"],
                    "config": {
                        "analysis_type": "statistical",
                        "include_visualizations": True
                    }
                },
                {
                    "id": "generate",
                    "agent_type": "generation",
                    "action": "generate_text",
                    "dependencies": ["analyze"],
                    "config": {
                        "content_type": "summary",
                        "audience": "data_scientists"
                    }
                }
            ]
        
        return base_payload

    @staticmethod
    def create_api_test_payloads() -> Dict[str, Any]:
        """Create payloads for API testing"""
        return {
            "create_agent": {
                "agent_type": "analysis",
                "agent_id": "api_test_agent",
                "config": {
                    "processing_delay": 0.01,
                    "max_concurrent_tasks": 5,
                    "custom_settings": {
                        "api_test_mode": True,
                        "response_delay": 0.05
                    }
                }
            },
            "execute_workflow": {
                "initial_data": {
                    "test_data": {
                        "sample_records": [
                            {"id": 1, "value": 100, "category": "A"},
                            {"id": 2, "value": 200, "category": "B"},
                            {"id": 3, "value": 150, "category": "A"}
                        ],
                        "analysis_config": {
                            "group_by": "category",
                            "metrics": ["sum", "count", "average"]
                        }
                    }
                }
            },
            "store_memory": {
                "key": "api_test_data",
                "value": {
                    "test_timestamp": datetime.utcnow().isoformat(),
                    "test_payload": {
                        "agents_created": 0,
                        "workflows_executed": 0,
                        "tests_run": 1
                    },
                    "sample_data": [1, 2, 3, 4, 5]
                },
                "namespace": "api_tests",
                "ttl": 3600,
                "metadata": {
                    "created_by": "api_test",
                    "test_suite": "integration",
                    "version": "1.0"
                }
            }
        }

    @staticmethod
    def create_load_test_payloads(num_agents: int = 10, num_workflows: int = 5) -> Dict[str, Any]:
        """Create payloads for load testing"""
        return {
            "bulk_agent_creation": [
                {
                    "agent_type": "analysis" if i % 3 == 0 else "generation" if i % 3 == 1 else "validation",
                    "agent_id": f"load_test_agent_{i:04d}",
                    "config": {
                        "processing_delay": 0.001,  # Very fast for load testing
                        "load_test_mode": True
                    }
                }
                for i in range(num_agents)
            ],
            "bulk_memory_operations": [
                {
                    "key": f"load_test_key_{i:04d}",
                    "value": {
                        "batch_id": i // 100,
                        "data": f"load_test_data_{i}",
                        "test_index": i,
                        "timestamp": datetime.utcnow().isoformat()
                    },
                    "namespace": f"load_test_batch_{i // 100}",
                    "ttl": 3600
                }
                for i in range(num_workflows * 20)
            ],
            "concurrent_workflows": [
                {
                    "workflow_id": f"load_test_workflow_{i:03d}",
                    "name": f"Load Test Workflow {i}",
                    "steps": [
                        {
                            "id": "process",
                            "agent_type": "analysis" if i % 2 == 0 else "generation",
                            "action": "analyze_data" if i % 2 == 0 else "generate_text",
                            "dependencies": []
                        }
                    ],
                    "entry_point": "process",
                    "initial_data": {
                        "workflow_index": i,
                        "load_test_mode": True,
                        "expected_duration": 0.5
                    }
                }
                for i in range(num_workflows)
            ]
        }


# Pytest fixtures using the factories
@pytest.fixture
def websocket_event_factory():
    """Factory for creating WebSocket events"""
    return WebSocketEventFactory()


@pytest.fixture
def project_payload_factory():
    """Factory for creating project payloads"""
    return ProjectPayloadFactory()


@pytest.fixture
def mock_websocket_events(websocket_event_factory):
    """Mock WebSocket events for testing"""
    events = [
        websocket_event_factory.create_agent_status_event("agent_1", "idle", "running"),
        websocket_event_factory.create_agent_status_event("agent_1", "running", "completed"),
        websocket_event_factory.create_workflow_event("workflow_1", "exec_123", "completed", 3, 0),
        websocket_event_factory.create_memory_event("default", "test_key", "stored", "test_value"),
        websocket_event_factory.create_error_event("AgentTimeout", "Agent agent_2 timed out", {"agent_id": "agent_2"}),
        websocket_event_factory.create_heartbeat_event(),
        websocket_event_factory.create_metric_event("requests_per_second", 42.5, "rps", {"endpoint": "/agents"}),
        websocket_event_factory.create_agent_status_event("agent_3", "idle", "failed"),
    ]
    return events


@pytest.fixture
def sample_project_payloads(project_payload_factory):
    """Sample project payloads for testing"""
    return {
        "data_analysis": project_payload_factory.create_data_analysis_payload(
            "customer_data",
            ["customer_lifetime_value", "churn_rate", "acquisition_cost"],
            "last_12_months"
        ),
        "content_generation": project_payload_factory.create_content_generation_payload(
            "Generate a quarterly business review summary",
            "report",
            "professional",
            "long"
        ),
        "data_validation": project_payload_factory.create_data_validation_payload(
            [{"id": 1, "name": "John", "email": "john@example.com"}],
            validation_level="strict"
        ),
        "workflow_pipeline": project_payload_factory.create_multi_agent_workflow_payload("content_pipeline"),
        "api_test_payloads": project_payload_factory.create_api_test_payloads(),
        "load_test_payloads": project_payload_factory.create_load_test_payloads(5, 3)
    }


@pytest.fixture
def bulk_websocket_events(websocket_event_factory):
    """Generate bulk WebSocket events for testing"""
    events = []
    
    # Generate events for multiple agents
    for agent_id in [f"agent_{i:03d}" for i in range(20)]:
        events.append(websocket_event_factory.create_agent_status_event(agent_id, "idle", "running"))
        events.append(websocket_event_factory.create_agent_status_event(agent_id, "running", "completed"))
    
    # Generate workflow events
    for i in range(10):
        execution_id = f"exec_{i:04d}"
        workflow_id = f"workflow_{i % 3:01d}"
        events.append(websocket_event_factory.create_workflow_event(
            workflow_id, execution_id, "completed", 
            steps_completed=i % 5 + 1, steps_failed=0
        ))
    
    # Generate memory events
    for i in range(50):
        events.append(websocket_event_factory.create_memory_event(
            "default", f"bulk_key_{i:04d}", "stored", f"bulk_value_{i}"
        ))
    
    # Generate metrics
    for i in range(100):
        events.append(websocket_event_factory.create_metric_event(
            "test_metric", 
            i * 1.5, 
            "count",
            {"batch": f"batch_{i % 10}", "test_run": "bulk_events"}
        ))
    
    return events


@pytest.fixture
def stress_test_payloads(project_payload_factory):
    """Payloads for stress testing"""
    return {
        "many_small_workflows": project_payload_factory.create_multi_agent_workflow_payload("content_pipeline"),
        "large_data_payload": project_payload_factory.create_data_analysis_payload(
            "stress_test_large_dataset",
            [f"metric_{i}" for i in range(50)],
            "all_time"
        ),
        "deep_validation": project_payload_factory.create_data_validation_payload(
            [{"nested": {"deep": {"very_deep": {"value": i}}}} for i in range(100)],
            validation_level="strict"
        ),
        "concurrent_operations": {
            "parallel_agents": project_payload_factory.create_load_test_payloads(50, 10),
            "bulk_memory": project_payload_factory.create_load_test_payloads(0, 20)["bulk_memory_operations"]
        }
    }


@pytest.fixture
def websocket_connection_mock():
    """Mock WebSocket connection for testing"""
    class MockWebSocket:
        def __init__(self):
            self.sent_messages = []
            self.is_closed = False
        
        async def send_json(self, data: Dict[str, Any]):
            if self.is_closed:
                raise ConnectionError("WebSocket is closed")
            self.sent_messages.append(data)
        
        async def close(self):
            self.is_closed = True
        
        def get_sent_messages(self) -> List[Dict[str, Any]]:
            return self.sent_messages.copy()
    
    return MockWebSocket


@pytest.fixture
async def websocket_server_mock():
    """Mock WebSocket server for testing"""
    class MockWebSocketServer:
        def __init__(self):
            self.connections = []
            self.events_to_broadcast = []
        
        async def accept_connection(self, websocket):
            self.connections.append(websocket)
        
        async def broadcast(self, event: Dict[str, Any]):
            self.events_to_broadcast.append(event)
            # In real implementation, would send to all connections
            for connection in self.connections:
                await connection.send_json(event)
        
        def get_connections_count(self) -> int:
            return len(self.connections)
        
        def get_broadcasted_events(self) -> List[Dict[str, Any]]:
            return self.events_to_broadcast.copy()
    
    return MockWebSocketServer()


# Utility functions for test data generation
def generate_test_dataset(size: int = 100) -> List[Dict[str, Any]]:
    """Generate a test dataset for analysis"""
    import random
    import string
    
    dataset = []
    categories = ["A", "B", "C", "D"]
    regions = ["North", "South", "East", "West"]
    
    for i in range(size):
        dataset.append({
            "id": i + 1,
            "value": random.randint(10, 1000),
            "category": random.choice(categories),
            "region": random.choice(regions),
            "date": (datetime.now() - timedelta(days=random.randint(0, 365))).isoformat(),
            "description": ''.join(random.choices(string.ascii_letters, k=20))
        })
    
    return dataset


def generate_test_schema() -> Dict[str, Any]:
    """Generate a test schema for validation"""
    return {
        "type": "object",
        "properties": {
            "id": {"type": "number", "minimum": 1},
            "value": {"type": "number", "minimum": 0},
            "category": {
                "type": "string",
                "enum": ["A", "B", "C", "D"]
            },
            "region": {
                "type": "string", 
                "enum": ["North", "South", "East", "West"]
            },
            "date": {"type": "string", "format": "date-time"},
            "description": {"type": "string", "maxLength": 100}
        },
        "required": ["id", "value", "category", "region"]
    }


@pytest.fixture
def test_dataset_generator():
    """Fixture providing test dataset generation"""
    return generate_test_dataset


@pytest.fixture
def test_schema_generator():
    """Fixture providing test schema generation"""
    return generate_test_schema