from typing import Dict, Any, Optional
from src.agents.base import BaseAgent
from src.agents.ui_designer import UIDesignerAgent


class AgentRegistry:
    def __init__(self):
        self._agents: Dict[str, Dict[str, Any]] = {}
        self._register_default_agents()
    
    def _register_default_agents(self):
        self.register_agent(
            name="ui_designer",
            agent_class=UIDesignerAgent,
            config={
                "description": "UI Designer Agent that produces color palettes, layout specs, and component inventories",
                "inputs": {
                    "product_vision": "string (required) - Product vision statement",
                    "personas": "array (required) - Target user personas",
                    "platform_constraints": "object (optional) - Platform-specific constraints",
                    "brand_guidelines": "object (optional) - Brand guidelines"
                },
                "outputs": {
                    "colors": "array - Color palette specifications",
                    "layout_hierarchy": "array - Layout structure tree",
                    "components": "array - Component inventory with variants",
                    "metadata": "object - Additional metadata"
                },
                "capabilities": [
                    "color_palette_generation",
                    "layout_design",
                    "component_specification",
                    "fallback_templates"
                ],
                "version": "1.0.0"
            }
        )
    
    def register_agent(self, name: str, agent_class: type, config: Dict[str, Any]) -> None:
        self._agents[name] = {
            "class": agent_class,
            "config": config
        }
    
    def get_agent_class(self, name: str) -> Optional[type]:
        agent_info = self._agents.get(name)
        if agent_info:
            return agent_info["class"]
        return None
    
    def get_agent_config(self, name: str) -> Optional[Dict[str, Any]]:
        agent_info = self._agents.get(name)
        if agent_info:
            return agent_info["config"]
        return None
    
    def list_agents(self) -> Dict[str, Dict[str, Any]]:
        return {
            name: info["config"]
            for name, info in self._agents.items()
        }
    
    def create_agent(self, name: str, shared_memory: Optional[Any] = None, **kwargs) -> Optional[BaseAgent]:
        agent_class = self.get_agent_class(name)
        if not agent_class:
            return None
        return agent_class(shared_memory=shared_memory, **kwargs)


agent_registry = AgentRegistry()
