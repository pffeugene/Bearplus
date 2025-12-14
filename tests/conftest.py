import pytest
import tempfile
import shutil
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock
from src.shared_memory.storage import SharedMemory


@pytest.fixture
def temp_storage_path():
    temp_dir = tempfile.mkdtemp()
    yield temp_dir
    shutil.rmtree(temp_dir)


@pytest.fixture
def shared_memory(temp_storage_path):
    return SharedMemory(storage_path=temp_storage_path)


@pytest.fixture
def mock_llm_client():
    client = AsyncMock()
    return client


@pytest.fixture
def sample_input_data():
    return {
        "product_vision": "A modern e-commerce platform for sustainable products",
        "personas": [
            {
                "name": "Eco-conscious Emma",
                "age": 32,
                "goals": ["Find sustainable products", "Track environmental impact"]
            }
        ],
        "platform_constraints": {
            "platform": "web",
            "responsive": True,
            "accessibility": "WCAG 2.1 AA"
        }
    }


@pytest.fixture
def sample_llm_response():
    return """{
        "colors": [
            {"name": "primary", "hex": "#2E7D32", "usage": "Primary actions"},
            {"name": "secondary", "hex": "#FFB300", "usage": "Secondary actions"}
        ],
        "layout_hierarchy": [
            {
                "id": "root",
                "type": "container",
                "children": ["header", "main"],
                "properties": {"width": "100%"}
            }
        ],
        "components": [
            {
                "name": "Button",
                "type": "button",
                "variants": ["primary", "secondary"],
                "props": {"size": "medium"}
            }
        ],
        "metadata": {"version": "1.0"}
    }"""


@pytest.fixture
def sample_output_data():
    return {
        "colors": [
            {"name": "primary", "hex": "#2E7D32", "usage": "Primary actions"},
            {"name": "secondary", "hex": "#FFB300", "usage": "Secondary actions"}
        ],
        "layout_hierarchy": [
            {
                "id": "root",
                "type": "container",
                "children": ["header", "main"],
                "properties": {"width": "100%"}
            }
        ],
        "components": [
            {
                "name": "Button",
                "type": "button",
                "variants": ["primary", "secondary"],
                "props": {"size": "medium"}
            }
        ],
        "metadata": {"version": "1.0"}
    }
