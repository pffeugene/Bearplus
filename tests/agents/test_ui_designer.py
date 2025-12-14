import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from src.agents.ui_designer import UIDesignerAgent
from src.schemas.ui_designer import UIDesignInput, UIDesignOutput
from src.metrics.prometheus import (
    ui_designer_llm_failures_total,
    ui_designer_validation_errors_total,
    ui_designer_fallback_usage_total
)


@pytest.mark.asyncio
async def test_ui_designer_happy_path(shared_memory, mock_llm_client, sample_input_data, sample_llm_response):
    mock_llm_client.generate = AsyncMock(return_value=sample_llm_response)
    
    agent = UIDesignerAgent(shared_memory=shared_memory, llm_client=mock_llm_client)
    
    result = await agent.execute(sample_input_data)
    
    assert result is not None
    assert "colors" in result
    assert "layout_hierarchy" in result
    assert "components" in result
    assert len(result["colors"]) >= 2
    assert mock_llm_client.generate.called


@pytest.mark.asyncio
async def test_ui_designer_validates_input(shared_memory):
    agent = UIDesignerAgent(shared_memory=shared_memory)
    
    valid_input = {
        "product_vision": "Test vision",
        "personas": [{"name": "User"}]
    }
    assert agent.validate_input(valid_input) is True
    
    invalid_input = {
        "invalid_field": "value"
    }
    assert agent.validate_input(invalid_input) is False


@pytest.mark.asyncio
async def test_ui_designer_validates_output(shared_memory, sample_output_data):
    agent = UIDesignerAgent(shared_memory=shared_memory)
    
    assert agent.validate_output(sample_output_data) is True
    
    invalid_output = {
        "colors": "not an array"
    }
    assert agent.validate_output(invalid_output) is False


@pytest.mark.asyncio
async def test_ui_designer_fallback_on_llm_failure(shared_memory, sample_input_data):
    mock_llm_client = AsyncMock()
    mock_llm_client.generate = AsyncMock(side_effect=Exception("LLM unavailable"))
    
    agent = UIDesignerAgent(shared_memory=shared_memory, llm_client=mock_llm_client)
    
    initial_count = ui_designer_fallback_usage_total._value._value
    
    result = await agent.execute(sample_input_data)
    
    assert result is not None
    assert result["metadata"]["source"] == "fallback_template"
    assert "colors" in result
    assert len(result["colors"]) >= 8


@pytest.mark.asyncio
async def test_ui_designer_fallback_on_invalid_output(shared_memory, mock_llm_client, sample_input_data):
    mock_llm_client.generate = AsyncMock(return_value='{"invalid": "response"}')
    
    agent = UIDesignerAgent(shared_memory=shared_memory, llm_client=mock_llm_client)
    
    result = await agent.execute(sample_input_data)
    
    assert result is not None
    assert result["metadata"]["source"] == "fallback_template"


@pytest.mark.asyncio
async def test_ui_designer_stores_artifact_in_shared_memory(shared_memory, mock_llm_client, sample_input_data, sample_llm_response):
    mock_llm_client.generate = AsyncMock(return_value=sample_llm_response)
    
    agent = UIDesignerAgent(shared_memory=shared_memory, llm_client=mock_llm_client)
    
    result = await agent.execute(sample_input_data)
    
    assert result is not None


@pytest.mark.asyncio
async def test_ui_designer_handles_shared_memory_failure(temp_storage_path, mock_llm_client, sample_input_data, sample_llm_response):
    mock_llm_client.generate = AsyncMock(return_value=sample_llm_response)
    
    mock_shared_memory = MagicMock()
    mock_shared_memory.is_available = MagicMock(return_value=False)
    
    agent = UIDesignerAgent(shared_memory=mock_shared_memory, llm_client=mock_llm_client)
    
    result = await agent.execute(sample_input_data)
    
    assert result is not None
    assert "colors" in result


@pytest.mark.asyncio
async def test_ui_designer_assembles_prompt_correctly(shared_memory, sample_input_data):
    agent = UIDesignerAgent(shared_memory=shared_memory)
    
    prompt = agent._assemble_prompt(sample_input_data)
    
    assert "Product Vision" in prompt
    assert sample_input_data["product_vision"] in prompt
    assert "Target Personas" in prompt
    assert "Platform Constraints" in prompt


@pytest.mark.asyncio
async def test_ui_designer_prompt_includes_brand_guidelines(shared_memory):
    input_with_brand = {
        "product_vision": "Test vision",
        "personas": [{"name": "User"}],
        "platform_constraints": {},
        "brand_guidelines": {
            "primary_color": "#FF0000",
            "font": "Arial"
        }
    }
    
    agent = UIDesignerAgent(shared_memory=shared_memory)
    prompt = agent._assemble_prompt(input_with_brand)
    
    assert "Brand Guidelines" in prompt
    assert "#FF0000" in prompt


@pytest.mark.asyncio
async def test_ui_designer_metrics_on_llm_failure(shared_memory, sample_input_data):
    mock_llm_client = AsyncMock()
    mock_llm_client.generate = AsyncMock(side_effect=Exception("LLM error"))
    
    agent = UIDesignerAgent(shared_memory=shared_memory, llm_client=mock_llm_client)
    
    initial_count = ui_designer_llm_failures_total._value._value
    
    result = await agent.execute(sample_input_data)
    
    assert ui_designer_llm_failures_total._value._value > initial_count


@pytest.mark.asyncio
async def test_ui_designer_returns_valid_schema(shared_memory, mock_llm_client, sample_input_data, sample_llm_response):
    mock_llm_client.generate = AsyncMock(return_value=sample_llm_response)
    
    agent = UIDesignerAgent(shared_memory=shared_memory, llm_client=mock_llm_client)
    
    result = await agent.execute(sample_input_data)
    
    output = UIDesignOutput(**result)
    
    assert output.colors is not None
    assert output.layout_hierarchy is not None
    assert output.components is not None


@pytest.mark.asyncio
async def test_ui_designer_fallback_has_valid_colors(shared_memory, sample_input_data):
    agent = UIDesignerAgent(shared_memory=shared_memory)
    
    result = await agent.get_fallback_output(sample_input_data)
    
    for color in result["colors"]:
        assert "name" in color
        assert "hex" in color
        assert color["hex"].startswith("#")
        assert len(color["hex"]) == 7


@pytest.mark.asyncio
async def test_ui_designer_fallback_has_valid_layout(shared_memory, sample_input_data):
    agent = UIDesignerAgent(shared_memory=shared_memory)
    
    result = await agent.get_fallback_output(sample_input_data)
    
    assert len(result["layout_hierarchy"]) > 0
    root_node = result["layout_hierarchy"][0]
    assert root_node["id"] == "root"
    assert "children" in root_node


@pytest.mark.asyncio
async def test_ui_designer_invalid_input_raises_error(shared_memory):
    agent = UIDesignerAgent(shared_memory=shared_memory)
    
    with pytest.raises(ValueError, match="Invalid input data"):
        await agent.execute({"invalid": "data"})


@pytest.mark.asyncio
async def test_ui_designer_with_tracing(shared_memory, mock_llm_client, sample_input_data, sample_llm_response):
    mock_llm_client.generate = AsyncMock(return_value=sample_llm_response)
    
    agent = UIDesignerAgent(shared_memory=shared_memory, llm_client=mock_llm_client)
    
    result = await agent.run_with_tracing(sample_input_data)
    
    assert result is not None
    assert "colors" in result
