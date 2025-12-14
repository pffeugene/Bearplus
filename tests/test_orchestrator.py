import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from src.orchestrator.orchestrator import Orchestrator
from src.agents.ui_designer import UIDesignerAgent


@pytest.mark.asyncio
async def test_orchestrator_invoke_agent(shared_memory, sample_input_data, sample_output_data):
    with patch.object(UIDesignerAgent, 'run_with_tracing', new_callable=AsyncMock) as mock_run:
        mock_run.return_value = sample_output_data
        
        orchestrator = Orchestrator(shared_memory=shared_memory)
        
        result = await orchestrator.invoke_agent("ui_designer", sample_input_data)
        
        assert result["status"] == "completed"
        assert "task_id" in result
        assert result["output"] == sample_output_data


@pytest.mark.asyncio
async def test_orchestrator_stores_task(shared_memory, sample_input_data, sample_output_data):
    with patch.object(UIDesignerAgent, 'run_with_tracing', new_callable=AsyncMock) as mock_run:
        mock_run.return_value = sample_output_data
        
        orchestrator = Orchestrator(shared_memory=shared_memory)
        
        result = await orchestrator.invoke_agent("ui_designer", sample_input_data)
        
        task_id = result["task_id"]
        task_data = orchestrator.get_task_status(task_id)
        
        assert task_data is not None
        assert task_data["status"] == "completed"


@pytest.mark.asyncio
async def test_orchestrator_handles_agent_failure(shared_memory, sample_input_data):
    with patch.object(UIDesignerAgent, 'run_with_tracing', new_callable=AsyncMock) as mock_run:
        mock_run.side_effect = Exception("Agent execution failed")
        
        orchestrator = Orchestrator(shared_memory=shared_memory)
        
        with pytest.raises(Exception, match="Agent execution failed"):
            await orchestrator.invoke_agent("ui_designer", sample_input_data)


@pytest.mark.asyncio
async def test_orchestrator_invalid_agent(shared_memory, sample_input_data):
    orchestrator = Orchestrator(shared_memory=shared_memory)
    
    with pytest.raises(ValueError, match="not found in registry"):
        await orchestrator.invoke_agent("nonexistent_agent", sample_input_data)


def test_orchestrator_list_available_agents(shared_memory):
    orchestrator = Orchestrator(shared_memory=shared_memory)
    
    agents = orchestrator.list_available_agents()
    
    assert "ui_designer" in agents
    assert "description" in agents["ui_designer"]


def test_orchestrator_get_task_status_not_found(shared_memory):
    orchestrator = Orchestrator(shared_memory=shared_memory)
    
    task_data = orchestrator.get_task_status("nonexistent-task-id")
    
    assert task_data is None


@pytest.mark.asyncio
async def test_orchestrator_with_custom_task_id(shared_memory, sample_input_data, sample_output_data):
    with patch.object(UIDesignerAgent, 'run_with_tracing', new_callable=AsyncMock) as mock_run:
        mock_run.return_value = sample_output_data
        
        orchestrator = Orchestrator(shared_memory=shared_memory)
        
        custom_task_id = "custom-task-123"
        result = await orchestrator.invoke_agent("ui_designer", sample_input_data, task_id=custom_task_id)
        
        assert result["task_id"] == custom_task_id
