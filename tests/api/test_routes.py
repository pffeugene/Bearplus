"""Tests for API routes."""

import pytest


def test_root_endpoint(test_client):
    """Test root endpoint."""
    response = test_client.get("/")

    assert response.status_code == 200
    data = response.json()
    assert data["name"] == "MetaDevDroid API"
    assert data["status"] == "running"


def test_health_endpoint(test_client):
    """Test health check endpoint."""
    response = test_client.get("/health")

    assert response.status_code == 200
    assert response.json()["status"] == "healthy"


def test_run_product_owner_agent(test_client, sample_project_brief):
    """Test running Product Owner agent via API."""
    response = test_client.post(
        "/api/v1/agents/product-owner/run",
        json={"project_brief": sample_project_brief},
    )

    assert response.status_code == 200
    data = response.json()

    assert "run_id" in data
    assert "status" in data
    assert "created_at" in data
    assert "prd_artifact" in data

    prd = data["prd_artifact"]
    assert prd is not None
    assert "project_name" in prd
    assert "executive_summary" in prd
    assert "personas" in prd
    assert "requirements" in prd
    assert "success_metrics" in prd


def test_run_product_owner_agent_with_context(test_client, sample_project_brief):
    """Test running Product Owner agent with additional context."""
    response = test_client.post(
        "/api/v1/agents/product-owner/run",
        json={
            "project_brief": sample_project_brief,
            "additional_context": {"priority": "high", "team": "alpha"},
        },
    )

    assert response.status_code == 200
    data = response.json()
    assert "run_id" in data


def test_run_product_owner_agent_missing_brief(test_client):
    """Test running agent without project brief."""
    response = test_client.post(
        "/api/v1/agents/product-owner/run",
        json={},
    )

    assert response.status_code == 422


def test_get_product_owner_run(test_client, sample_project_brief):
    """Test getting a specific run."""
    run_response = test_client.post(
        "/api/v1/agents/product-owner/run",
        json={"project_brief": sample_project_brief},
    )
    run_id = run_response.json()["run_id"]

    response = test_client.get(f"/api/v1/agents/product-owner/runs/{run_id}")

    assert response.status_code == 200
    data = response.json()
    assert data["run_id"] == run_id
    assert data["prd_artifact"] is not None


def test_get_product_owner_run_not_found(test_client):
    """Test getting a non-existent run."""
    response = test_client.get("/api/v1/agents/product-owner/runs/nonexistent-id")

    assert response.status_code == 404
    assert "not found" in response.json()["detail"].lower()


def test_list_product_owner_runs(test_client, sample_project_brief):
    """Test listing all runs."""
    test_client.post(
        "/api/v1/agents/product-owner/run",
        json={"project_brief": sample_project_brief},
    )
    test_client.post(
        "/api/v1/agents/product-owner/run",
        json={"project_brief": "Another project"},
    )

    response = test_client.get("/api/v1/agents/product-owner/runs")

    assert response.status_code == 200
    data = response.json()
    assert isinstance(data, list)
    assert len(data) >= 2


def test_list_product_owner_runs_with_limit(test_client, sample_project_brief):
    """Test listing runs with limit."""
    for i in range(5):
        test_client.post(
            "/api/v1/agents/product-owner/run",
            json={"project_brief": f"{sample_project_brief} {i}"},
        )

    response = test_client.get("/api/v1/agents/product-owner/runs?limit=3")

    assert response.status_code == 200
    data = response.json()
    assert len(data) <= 3


def test_get_product_owner_artifacts(test_client, sample_project_brief):
    """Test getting artifacts from a run."""
    run_response = test_client.post(
        "/api/v1/agents/product-owner/run",
        json={"project_brief": sample_project_brief},
    )
    run_id = run_response.json()["run_id"]

    response = test_client.get(f"/api/v1/agents/product-owner/artifacts/{run_id}")

    assert response.status_code == 200
    data = response.json()
    assert "project_name" in data
    assert "executive_summary" in data
    assert "personas" in data
    assert "requirements" in data


def test_get_artifacts_not_found(test_client):
    """Test getting artifacts for non-existent run."""
    response = test_client.get("/api/v1/agents/product-owner/artifacts/nonexistent-id")

    assert response.status_code == 404


def test_search_prd_artifacts(test_client, sample_project_brief):
    """Test searching PRD artifacts."""
    test_client.post(
        "/api/v1/agents/product-owner/run",
        json={"project_brief": sample_project_brief},
    )

    response = test_client.post(
        "/api/v1/agents/product-owner/search?query=task%20management&n_results=5"
    )

    assert response.status_code == 200
    data = response.json()
    assert "query" in data
    assert "results" in data
    assert isinstance(data["results"], list)


def test_structured_json_response(test_client, sample_project_brief):
    """Test that API returns properly structured JSON."""
    response = test_client.post(
        "/api/v1/agents/product-owner/run",
        json={"project_brief": sample_project_brief},
    )

    assert response.status_code == 200
    data = response.json()

    assert data["status"] in ["pending", "running", "completed", "failed"]
    assert isinstance(data["metadata"], dict)

    if data["prd_artifact"]:
        prd = data["prd_artifact"]
        assert isinstance(prd["personas"], list)
        assert isinstance(prd["requirements"], list)
        assert isinstance(prd["success_metrics"], list)
