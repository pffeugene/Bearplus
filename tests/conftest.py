"""Shared test fixtures and configuration."""

import os
import tempfile
from typing import Generator
from unittest.mock import AsyncMock, Mock

import pytest
from fastapi.testclient import TestClient

from metadevdroid.agents.product_owner_agent import ProductOwnerAgent
from metadevdroid.api.main import app
from metadevdroid.memory.shared_memory import SharedMemory
from metadevdroid.orchestrator.pipeline import OrchestratorPipeline


@pytest.fixture
def temp_db() -> Generator[str, None, None]:
    """Create a temporary database for testing."""
    with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as f:
        db_path = f.name
    yield db_path
    if os.path.exists(db_path):
        os.unlink(db_path)


@pytest.fixture
def temp_chroma_dir() -> Generator[str, None, None]:
    """Create a temporary ChromaDB directory for testing."""
    with tempfile.TemporaryDirectory() as tmpdir:
        yield tmpdir


@pytest.fixture
def shared_memory(temp_db: str, temp_chroma_dir: str) -> SharedMemory:
    """Create a SharedMemory instance for testing."""
    return SharedMemory(db_path=temp_db, chroma_path=temp_chroma_dir)


@pytest.fixture
def mock_llm():
    """Create a mock LLM for testing."""
    mock = Mock()
    mock.invoke = Mock(return_value=Mock(content="Mocked LLM response"))
    return mock


@pytest.fixture
def mock_llm_with_json():
    """Create a mock LLM that returns valid JSON."""

    def create_response(prompt: str) -> Mock:
        prompt_lower = prompt.lower()
        
        if "project name" in prompt_lower:
            content = "TaskMaster Pro"
        elif "generate 5-8 product requirements" in prompt_lower or "for each requirement, provide:" in prompt_lower:
            content = """[
                {
                    "id": "REQ-001",
                    "title": "User Authentication",
                    "description": "Secure login system",
                    "priority": "high",
                    "category": "functional"
                }
            ]"""
        elif "create 2-3 detailed user personas" in prompt_lower or "for each persona, provide:" in prompt_lower:
            content = """[
                {
                    "name": "Tech-Savvy Manager",
                    "description": "A manager who embraces technology",
                    "goals": ["Improve team efficiency", "Track progress"],
                    "pain_points": ["Scattered tools", "Poor visibility"],
                    "characteristics": {"age_range": "30-45", "tech_level": "high"}
                }
            ]"""
        elif "define 3-5 success metrics" in prompt_lower or "for each metric, provide:" in prompt_lower:
            content = """[
                {
                    "name": "User Adoption",
                    "description": "Number of active users",
                    "target": "1000 users in Q1",
                    "measurement_method": "Track MAU"
                }
            ]"""
        else:
            content = "Mocked response for: " + prompt[:50]

        return Mock(content=content)

    mock = Mock()
    mock.invoke = Mock(side_effect=create_response)
    return mock


@pytest.fixture
def product_owner_agent(mock_llm_with_json, shared_memory):
    """Create a ProductOwnerAgent with mocked LLM."""
    return ProductOwnerAgent(llm=mock_llm_with_json, memory=shared_memory)


@pytest.fixture
def orchestrator(shared_memory):
    """Create an OrchestratorPipeline for testing."""
    return OrchestratorPipeline(memory=shared_memory)


@pytest.fixture
def test_client(shared_memory, orchestrator, mock_llm_with_json):
    """Create a test client for the FastAPI app."""
    from fastapi import FastAPI
    from fastapi.middleware.cors import CORSMiddleware
    from metadevdroid.api.routes import router
    
    test_app = FastAPI()
    
    test_app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    
    test_app.include_router(router, prefix="/api/v1")
    
    test_app.state.memory = shared_memory
    test_app.state.orchestrator = orchestrator
    test_app.state.orchestrator.register_product_owner_stage(llm=mock_llm_with_json)
    
    @test_app.get("/")
    async def root():
        return {
            "name": "MetaDevDroid API",
            "version": "0.1.0",
            "status": "running",
            "docs": "/docs",
        }
    
    @test_app.get("/health")
    async def health():
        return {"status": "healthy"}

    with TestClient(test_app) as client:
        yield client


@pytest.fixture
def sample_project_brief():
    """Sample project brief for testing."""
    return "Build a task management app for remote teams with real-time collaboration features"
