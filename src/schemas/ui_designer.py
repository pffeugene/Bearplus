from typing import List, Optional
from pydantic import BaseModel, Field


class ColorSpec(BaseModel):
    name: str = Field(..., description="Color name (e.g., 'primary', 'secondary')")
    hex: str = Field(..., pattern=r"^#[0-9A-Fa-f]{6}$", description="Hex color code")
    usage: str = Field(..., description="Usage context for the color")


class LayoutNode(BaseModel):
    id: str = Field(..., description="Unique identifier for the layout node")
    type: str = Field(..., description="Node type (e.g., 'container', 'grid', 'flex')")
    children: Optional[List[str]] = Field(default=None, description="Child node IDs")
    properties: dict = Field(default_factory=dict, description="Layout properties")


class ComponentSpec(BaseModel):
    name: str = Field(..., description="Component name")
    type: str = Field(..., description="Component type (e.g., 'button', 'input', 'card')")
    variants: List[str] = Field(default_factory=list, description="Available variants")
    props: dict = Field(default_factory=dict, description="Default properties")


class UIDesignOutput(BaseModel):
    colors: List[ColorSpec] = Field(..., description="Color palette for the project")
    layout_hierarchy: List[LayoutNode] = Field(..., description="Layout structure")
    components: List[ComponentSpec] = Field(..., description="Component inventory")
    metadata: dict = Field(default_factory=dict, description="Additional metadata")


class UIDesignInput(BaseModel):
    product_vision: str = Field(..., description="Product vision statement")
    personas: List[dict] = Field(..., description="Target user personas")
    platform_constraints: dict = Field(
        default_factory=dict,
        description="Platform-specific constraints (e.g., mobile, web, desktop)"
    )
    brand_guidelines: Optional[dict] = Field(
        default=None,
        description="Optional brand guidelines"
    )


class AgentRunRequest(BaseModel):
    input: UIDesignInput = Field(..., description="Input data for UI designer agent")
    idempotency_token: Optional[str] = Field(
        default=None,
        description="Optional token for request deduplication"
    )


class AgentTaskResponse(BaseModel):
    task_id: str = Field(..., description="Unique task identifier")
    status: str = Field(..., description="Task status (pending, running, completed, failed)")
    output: Optional[UIDesignOutput] = Field(default=None, description="Task output if completed")
    error: Optional[str] = Field(default=None, description="Error message if failed")
    created_at: str = Field(..., description="ISO timestamp of task creation")
    completed_at: Optional[str] = Field(default=None, description="ISO timestamp of completion")
    used_fallback: bool = Field(default=False, description="Whether fallback template was used")
