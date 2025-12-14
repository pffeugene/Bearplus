import json
from typing import Any, Dict, Optional
from datetime import datetime, timezone
from opentelemetry import trace

from src.agents.base import BaseAgent
from src.schemas.ui_designer import UIDesignInput, UIDesignOutput, ColorSpec, LayoutNode, ComponentSpec
from src.utils.logging import get_logger
from src.metrics.prometheus import (
    ui_designer_llm_failures_total,
    ui_designer_shared_memory_failures_total,
    ui_designer_validation_errors_total,
    ui_designer_fallback_usage_total
)


tracer = trace.get_tracer(__name__)
logger = get_logger()


class UIDesignerAgent(BaseAgent):
    def __init__(self, shared_memory: Optional[Any] = None, llm_client: Optional[Any] = None):
        super().__init__(name="ui_designer", shared_memory=shared_memory)
        self.llm_client = llm_client
    
    def validate_input(self, input_data: Dict[str, Any]) -> bool:
        try:
            UIDesignInput(**input_data)
            return True
        except Exception as e:
            logger.error("Input validation failed", extra={
                "error": str(e),
                "input_data": input_data
            })
            ui_designer_validation_errors_total.inc()
            return False
    
    def validate_output(self, output_data: Dict[str, Any]) -> bool:
        try:
            UIDesignOutput(**output_data)
            return True
        except Exception as e:
            logger.error("Output validation failed", extra={
                "error": str(e),
                "output_data": output_data
            })
            ui_designer_validation_errors_total.inc()
            return False
    
    async def get_fallback_output(self, input_data: Dict[str, Any]) -> Dict[str, Any]:
        with tracer.start_as_current_span("ui_designer.fallback") as span:
            span.set_attribute("fallback.triggered", True)
            ui_designer_fallback_usage_total.inc()
            
            logger.warning("Using fallback template", extra={
                "agent": self.name,
                "reason": "LLM or SharedMemory unavailable"
            })
            
            fallback_colors = [
                ColorSpec(name="primary", hex="#007BFF", usage="Primary actions and links"),
                ColorSpec(name="secondary", hex="#6C757D", usage="Secondary actions"),
                ColorSpec(name="success", hex="#28A745", usage="Success states"),
                ColorSpec(name="danger", hex="#DC3545", usage="Error states"),
                ColorSpec(name="warning", hex="#FFC107", usage="Warning states"),
                ColorSpec(name="info", hex="#17A2B8", usage="Informational states"),
                ColorSpec(name="light", hex="#F8F9FA", usage="Light backgrounds"),
                ColorSpec(name="dark", hex="#343A40", usage="Dark text and backgrounds")
            ]
            
            fallback_layout = [
                LayoutNode(
                    id="root",
                    type="container",
                    children=["header", "main", "footer"],
                    properties={"width": "100%", "display": "flex", "flexDirection": "column"}
                ),
                LayoutNode(
                    id="header",
                    type="flex",
                    children=["nav"],
                    properties={"height": "64px", "justifyContent": "space-between"}
                ),
                LayoutNode(
                    id="nav",
                    type="flex",
                    children=[],
                    properties={"gap": "16px"}
                ),
                LayoutNode(
                    id="main",
                    type="container",
                    children=["content"],
                    properties={"flex": "1", "padding": "24px"}
                ),
                LayoutNode(
                    id="content",
                    type="grid",
                    children=[],
                    properties={"gridTemplateColumns": "repeat(auto-fit, minmax(300px, 1fr))", "gap": "24px"}
                ),
                LayoutNode(
                    id="footer",
                    type="flex",
                    children=[],
                    properties={"height": "48px", "justifyContent": "center", "alignItems": "center"}
                )
            ]
            
            fallback_components = [
                ComponentSpec(
                    name="Button",
                    type="button",
                    variants=["primary", "secondary", "outline", "ghost"],
                    props={"size": "medium", "disabled": False}
                ),
                ComponentSpec(
                    name="Input",
                    type="input",
                    variants=["text", "email", "password", "number"],
                    props={"placeholder": "", "required": False}
                ),
                ComponentSpec(
                    name="Card",
                    type="card",
                    variants=["default", "elevated", "outlined"],
                    props={"padding": "16px", "borderRadius": "8px"}
                ),
                ComponentSpec(
                    name="Navigation",
                    type="nav",
                    variants=["horizontal", "vertical"],
                    props={"orientation": "horizontal"}
                ),
                ComponentSpec(
                    name="Modal",
                    type="modal",
                    variants=["default", "fullscreen"],
                    props={"backdrop": True, "closeOnEscape": True}
                )
            ]
            
            output = UIDesignOutput(
                colors=fallback_colors,
                layout_hierarchy=fallback_layout,
                components=fallback_components,
                metadata={
                    "source": "fallback_template",
                    "version": "1.0",
                    "generated_at": datetime.now(timezone.utc).isoformat()
                }
            )
            
            return output.model_dump()
    
    def _assemble_prompt(self, input_data: Dict[str, Any]) -> str:
        design_input = UIDesignInput(**input_data)
        
        prompt = f"""You are a UI/UX designer agent. Based on the following project requirements, create a comprehensive UI design specification.

Product Vision: {design_input.product_vision}

Target Personas:
{json.dumps(design_input.personas, indent=2)}

Platform Constraints:
{json.dumps(design_input.platform_constraints, indent=2)}
"""
        
        if design_input.brand_guidelines:
            prompt += f"\nBrand Guidelines:\n{json.dumps(design_input.brand_guidelines, indent=2)}"
        
        prompt += """

Please provide a complete UI design specification including:
1. Color palette (8-12 colors with names, hex codes, and usage descriptions)
2. Layout hierarchy (a tree structure of layout nodes with IDs, types, children, and properties)
3. Component inventory (5-10 reusable components with variants and default props)

Format your response as a JSON object with this structure:
{
  "colors": [{"name": "...", "hex": "#...", "usage": "..."}],
  "layout_hierarchy": [{"id": "...", "type": "...", "children": [...], "properties": {...}}],
  "components": [{"name": "...", "type": "...", "variants": [...], "props": {...}}],
  "metadata": {}
}
"""
        return prompt
    
    async def _call_llm(self, prompt: str) -> Dict[str, Any]:
        with tracer.start_as_current_span("ui_designer.llm_call") as span:
            try:
                if not self.llm_client:
                    raise Exception("LLM client not configured")
                
                response = await self.llm_client.generate(prompt)
                
                try:
                    result = json.loads(response)
                    span.set_attribute("llm.success", True)
                    return result
                except json.JSONDecodeError as e:
                    logger.error("Failed to parse LLM response as JSON", extra={
                        "error": str(e),
                        "response": response
                    })
                    raise
                    
            except Exception as e:
                span.set_attribute("llm.success", False)
                span.set_attribute("llm.error", str(e))
                ui_designer_llm_failures_total.inc()
                logger.error("LLM call failed", extra={
                    "error": str(e),
                    "agent": self.name
                })
                raise
    
    async def execute(self, input_data: Dict[str, Any]) -> Dict[str, Any]:
        with tracer.start_as_current_span("ui_designer.execute") as span:
            if not self.validate_input(input_data):
                raise ValueError("Invalid input data")
            
            logger.info("Starting UI designer execution", extra={
                "agent": self.name,
                "input_keys": list(input_data.keys())
            })
            
            try:
                prompt = self._assemble_prompt(input_data)
                output_data = await self._call_llm(prompt)
                
                if not self.validate_output(output_data):
                    logger.warning("LLM output validation failed, using fallback")
                    output_data = await self.get_fallback_output(input_data)
                    span.set_attribute("used_fallback", True)
                else:
                    span.set_attribute("used_fallback", False)
                
                if self.shared_memory and self.shared_memory.is_available():
                    try:
                        task_id = span.get_span_context().trace_id
                        self.shared_memory.store_ui_artifact(str(task_id), output_data)
                        logger.info("Stored UI artifact in SharedMemory", extra={
                            "task_id": str(task_id)
                        })
                    except Exception as e:
                        ui_designer_shared_memory_failures_total.inc()
                        logger.error("Failed to store in SharedMemory", extra={
                            "error": str(e)
                        })
                
                logger.info("UI designer execution completed", extra={
                    "agent": self.name,
                    "output_keys": list(output_data.keys())
                })
                
                return output_data
                
            except Exception as e:
                logger.error("UI designer execution failed", extra={
                    "agent": self.name,
                    "error": str(e)
                })
                
                output_data = await self.get_fallback_output(input_data)
                span.set_attribute("used_fallback", True)
                span.set_attribute("fallback_reason", "execution_error")
                
                return output_data
