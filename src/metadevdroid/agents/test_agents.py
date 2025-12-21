"""Simple test agents for orchestrator demonstration."""

import asyncio
import random
from typing import Any, Dict, Callable

import structlog


async def test_agent_handler(action: str, parameters: Dict[str, Any]) -> Any:
    """Simple test agent handler.
    
    Args:
        action: Action to perform
        parameters: Action parameters
        
    Returns:
        Action result
    """
    logger = structlog.get_logger(__name__)
    logger.info("Test agent executing", action=action, parameters=parameters)
    
    # Simulate some processing time
    processing_time = parameters.get("processing_time", random.uniform(0.1, 1.0))
    await asyncio.sleep(processing_time)
    
    # Simulate different actions
    if action == "echo":
        return {
            "type": "echo",
            "input": parameters.get("message", "No message"),
            "processed_at": asyncio.get_event_loop().time(),
        }
    
    elif action == "calculate":
        operation = parameters.get("operation", "add")
        a = parameters.get("a", 0)
        b = parameters.get("b", 0)
        
        if operation == "add":
            result = a + b
        elif operation == "multiply":
            result = a * b
        elif operation == "divide":
            result = a / b if b != 0 else "Error: Division by zero"
        else:
            result = f"Unknown operation: {operation}"
        
        return {
            "type": "calculation",
            "operation": operation,
            "operands": [a, b],
            "result": result,
        }
    
    elif action == "generate_report":
        report_type = parameters.get("report_type", "summary")
        data = parameters.get("data", {})
        
        report = {
            "type": "report",
            "report_type": report_type,
            "data_summary": {
                "keys": list(data.keys()) if isinstance(data, dict) else "not a dict",
                "size": len(data) if hasattr(data, "__len__") else "unknown",
            },
            "generated_at": asyncio.get_event_loop().time(),
        }
        
        return report
    
    elif action == "delay":
        delay = parameters.get("delay", 1.0)
        await asyncio.sleep(delay)
        return {
            "type": "delay",
            "requested_delay": delay,
            "actual_delay": delay,
            "completed_at": asyncio.get_event_loop().time(),
        }
    
    else:
        return {
            "type": "unknown_action",
            "action": action,
            "parameters": parameters,
            "message": "Action not implemented",
        }


async def hello_agent_handler(action: str, parameters: Dict[str, Any]) -> Any:
    """Simple hello world agent handler.
    
    Args:
        action: Action to perform
        parameters: Action parameters
        
    Returns:
        Action result
    """
    logger = structlog.get_logger(__name__)
    logger.info("Hello agent executing", action=action, parameters=parameters)
    
    if action == "greet":
        name = parameters.get("name", "World")
        greeting = parameters.get("greeting", "Hello")
        message = f"{greeting}, {name}!"
        
        return {
            "type": "greeting",
            "message": message,
            "name": name,
            "greeting": greeting,
        }
    
    else:
        return {
            "type": "hello_agent_response",
            "action": action,
            "parameters": parameters,
            "message": "Hello agent received your request!",
        }


# Registry of test agents
TEST_AGENTS = {
    "test_agent": test_agent_handler,
    "hello_agent": hello_agent_handler,
}


def get_test_agent_handler(agent_id: str) -> Callable[[str, Dict[str, Any]], Any]:
    """Get a test agent handler by ID.
    
    Args:
        agent_id: Agent identifier
        
    Returns:
        Agent handler function
    """
    return TEST_AGENTS.get(agent_id, test_agent_handler)


def register_test_agent(agent_id: str, handler: Callable[[str, Dict[str, Any]], Any]) -> None:
    """Register a new test agent.
    
    Args:
        agent_id: Agent identifier
        handler: Agent handler function
    """
    global TEST_AGENTS
    TEST_AGENTS[agent_id] = handler