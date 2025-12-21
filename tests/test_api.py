"""Tests for API endpoints."""

import pytest
from fastapi.testclient import TestClient
from metadevdroid.api.app import create_app


def test_create_app():
    """Test application creation."""
    app = create_app()
    client = TestClient(app)
    
    # Test health endpoint
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"
    
    # Test root endpoint
    response = client.get("/")
    assert response.status_code == 200
    assert "Welcome to MetaDevDroid" in response.json()["message"]
    
    # Test config endpoint
    response = client.get("/api/config")
    assert response.status_code == 200
    config = response.json()
    assert "app_name" in config
    assert "app_version" in config
    assert "environment" in config


def test_agents_endpoint():
    """Test agents listing endpoint."""
    app = create_app()
    client = TestClient(app)
    
    # Test agents endpoint
    response = client.get("/api/agents")
    assert response.status_code == 200
    agents = response.json()["agents"]
    assert len(agents) == 2
    
    # Check agent structure
    for agent in agents:
        assert "agent_id" in agent
        assert "name" in agent
        assert "description" in agent
        assert "tools" in agent


def test_agent_execution():
    """Test agent execution endpoint."""
    app = create_app()
    client = TestClient(app)
    
    # Test code agent execution
    response = client.post(
        "/api/agent/code/execute",
        json={
            "query": "def hello(): return 'world'"
        }
    )
    assert response.status_code == 200
    result = response.json()
    assert "response" in result
    assert "agent_id" in result
    
    # Test dev assistant execution
    response = client.post(
        "/api/agent/dev/execute",
        json={
            "query": "How do I set up a Python project?"
        }
    )
    assert response.status_code == 200
    result = response.json()
    assert "response" in result
    assert "agent_id" in result


def test_invalid_agent():
    """Test error handling for invalid agent."""
    app = create_app()
    client = TestClient(app)
    
    response = client.post(
        "/api/agent/invalid_agent/execute",
        json={"query": "test"}
    )
    assert response.status_code == 404
    assert "Agent invalid_agent not found" in response.json()["detail"]


def test_missing_query():
    """Test error handling for missing query."""
    app = create_app()
    client = TestClient(app)
    
    response = client.post(
        "/api/agent/code/execute",
        json={}
    )
    assert response.status_code == 400
    assert "Query is required" in response.json()["detail"]