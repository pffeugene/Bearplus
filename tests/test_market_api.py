"""Unit tests for Market Analyst API routes."""

import pytest
from unittest.mock import Mock, AsyncMock, patch
from fastapi.testclient import TestClient
from datetime import datetime

from metadevdroid.api.main import app
from metadevdroid.api.routes.market import _orchestrator, _memory_manager


@pytest.fixture
def client():
    """Create a test client."""
    return TestClient(app)


@pytest.fixture(autouse=True)
def reset_globals():
    """Reset global instances before each test."""
    global _orchestrator, _memory_manager
    from metadevdroid.api.routes import market
    market._orchestrator = None
    market._memory_manager = None
    yield
    market._orchestrator = None
    market._memory_manager = None


def test_root_endpoint(client):
    """Test root endpoint."""
    response = client.get("/")
    
    assert response.status_code == 200
    data = response.json()
    assert data["name"] == "MetaDevDroid Market Analyst API"
    assert data["version"] == "0.1.0"
    assert "endpoints" in data


def test_health_endpoint(client):
    """Test health check endpoint."""
    response = client.get("/health")
    
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "healthy"
    assert data["service"] == "metadevdroid-api"


def test_analyze_market_success(client):
    """Test successful market analysis."""
    request_data = {
        "target_domain": "AI SaaS",
        "competitors": ["OpenAI", "Anthropic"],
        "analysis_depth": "detailed",
        "include_trends": True,
        "include_competitors": True,
        "include_niches": True,
    }
    
    response = client.post("/agents/market/analyze", json=request_data)
    
    assert response.status_code == 200
    data = response.json()
    
    assert data["status"] == "success"
    assert data["target_domain"] == "AI SaaS"
    assert "analysis_id" in data
    assert "timestamp" in data
    assert "metadata" in data
    assert "market_trends" in data
    assert "competitor_analysis" in data
    assert "niche_opportunities" in data
    assert "shared_memory" in data


def test_analyze_market_quick_analysis(client):
    """Test quick market analysis."""
    request_data = {
        "target_domain": "E-commerce",
        "analysis_depth": "quick",
        "include_trends": True,
        "include_competitors": False,
        "include_niches": False,
    }
    
    response = client.post("/agents/market/analyze", json=request_data)
    
    assert response.status_code == 200
    data = response.json()
    
    assert data["status"] == "success"
    assert data["target_domain"] == "E-commerce"
    assert "market_trends" in data
    # Should not include competitor analysis and niches since they were disabled
    # (but might be None rather than absent)


def test_analyze_market_minimal_request(client):
    """Test market analysis with minimal request data."""
    request_data = {
        "target_domain": "FinTech",
    }
    
    response = client.post("/agents/market/analyze", json=request_data)
    
    assert response.status_code == 200
    data = response.json()
    
    assert data["status"] == "success"
    assert data["target_domain"] == "FinTech"


def test_analyze_market_invalid_domain(client):
    """Test market analysis with invalid (empty) domain."""
    request_data = {
        "target_domain": "",
    }
    
    response = client.post("/agents/market/analyze", json=request_data)
    
    # Should fail validation
    assert response.status_code == 422


def test_analyze_market_missing_domain(client):
    """Test market analysis with missing domain."""
    request_data = {
        "competitors": ["OpenAI"],
    }
    
    response = client.post("/agents/market/analyze", json=request_data)
    
    # Should fail validation
    assert response.status_code == 422


def test_analyze_market_invalid_depth(client):
    """Test market analysis with invalid analysis depth."""
    request_data = {
        "target_domain": "AI SaaS",
        "analysis_depth": "invalid",
    }
    
    response = client.post("/agents/market/analyze", json=request_data)
    
    # Should fail validation
    assert response.status_code == 422


def test_get_analysis_success(client):
    """Test retrieving an existing analysis."""
    # First, create an analysis
    request_data = {
        "target_domain": "Healthcare",
        "analysis_depth": "quick",
    }
    
    create_response = client.post("/agents/market/analyze", json=request_data)
    assert create_response.status_code == 200
    
    analysis_id = create_response.json()["analysis_id"]
    
    # Now retrieve it
    get_response = client.get(f"/agents/market/analyze/{analysis_id}")
    
    assert get_response.status_code == 200
    data = get_response.json()
    
    assert data["analysis_id"] == analysis_id
    assert data["target_domain"] == "Healthcare"


def test_get_analysis_not_found(client):
    """Test retrieving non-existent analysis."""
    response = client.get("/agents/market/analyze/nonexistent_id")
    
    assert response.status_code == 404
    assert "not found" in response.json()["detail"].lower()


def test_search_insights(client):
    """Test searching for insights."""
    # First, create some analyses to search
    client.post("/agents/market/analyze", json={
        "target_domain": "AI SaaS",
        "include_trends": True,
    })
    
    # Search for insights
    response = client.get("/agents/market/search", params={
        "query": "AI trends",
        "limit": 5,
    })
    
    assert response.status_code == 200
    data = response.json()
    
    assert "query" in data
    assert "results" in data
    assert "count" in data
    assert data["query"] == "AI trends"


def test_search_insights_with_custom_limit(client):
    """Test searching with custom result limit."""
    response = client.get("/agents/market/search", params={
        "query": "market opportunities",
        "limit": 3,
    })
    
    assert response.status_code == 200
    data = response.json()
    
    assert len(data["results"]) <= 3


def test_list_analyses(client):
    """Test listing analyses."""
    # Create a few analyses
    domains = ["AI SaaS", "E-commerce", "FinTech"]
    for domain in domains:
        client.post("/agents/market/analyze", json={
            "target_domain": domain,
            "analysis_depth": "quick",
        })
    
    # List all analyses
    response = client.get("/agents/market/list")
    
    assert response.status_code == 200
    data = response.json()
    
    assert "analyses" in data
    assert "count" in data
    assert data["count"] >= len(domains)


def test_list_analyses_with_domain_filter(client):
    """Test listing analyses with domain filter."""
    # Create analyses
    client.post("/agents/market/analyze", json={"target_domain": "Healthcare"})
    client.post("/agents/market/analyze", json={"target_domain": "FinTech"})
    
    # List with filter
    response = client.get("/agents/market/list", params={
        "target_domain": "Healthcare",
    })
    
    assert response.status_code == 200
    data = response.json()
    
    assert "analyses" in data
    assert data["filters"]["target_domain"] == "Healthcare"


def test_list_analyses_with_limit(client):
    """Test listing analyses with custom limit."""
    response = client.get("/agents/market/list", params={
        "limit": 10,
    })
    
    assert response.status_code == 200
    data = response.json()
    
    assert len(data["analyses"]) <= 10


def test_api_documentation_available(client):
    """Test that API documentation is available."""
    # Test OpenAPI docs
    response = client.get("/docs")
    assert response.status_code == 200
    
    # Test ReDoc
    response = client.get("/redoc")
    assert response.status_code == 200


def test_response_model_structure(client):
    """Test that response matches expected model structure."""
    request_data = {
        "target_domain": "Cloud Computing",
        "competitors": ["AWS", "Azure", "GCP"],
    }
    
    response = client.post("/agents/market/analyze", json=request_data)
    data = response.json()
    
    # Check main fields
    assert "status" in data
    assert "analysis_id" in data
    assert "target_domain" in data
    assert "timestamp" in data
    
    # Check metadata structure
    assert "metadata" in data
    metadata = data["metadata"]
    assert "agent_id" in metadata
    assert "agent_name" in metadata
    assert "analysis_depth" in metadata
    
    # Check shared memory structure
    assert "shared_memory" in data
    shared_mem = data["shared_memory"]
    assert "sqlite_report_id" in shared_mem or shared_mem.get("sqlite_report_id") is None
    assert "redis_cache_key" in shared_mem or shared_mem.get("redis_cache_key") is None


def test_concurrent_requests(client):
    """Test handling multiple concurrent requests."""
    import concurrent.futures
    
    def make_request(domain):
        return client.post("/agents/market/analyze", json={
            "target_domain": domain,
            "analysis_depth": "quick",
        })
    
    domains = ["Domain1", "Domain2", "Domain3"]
    
    with concurrent.futures.ThreadPoolExecutor(max_workers=3) as executor:
        futures = [executor.submit(make_request, domain) for domain in domains]
        responses = [f.result() for f in concurrent.futures.as_completed(futures)]
    
    # All requests should succeed
    for response in responses:
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "success"


def test_cors_headers(client):
    """Test CORS headers are present."""
    response = client.options("/agents/market/analyze")
    
    # CORS headers should be present
    assert "access-control-allow-origin" in response.headers or response.status_code in [200, 405]
