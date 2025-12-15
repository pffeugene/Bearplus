from __future__ import annotations

from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class ArchitectDesignRequest(BaseModel):
    run_id: Optional[str] = Field(default=None, description="Client-provided run id; generated if omitted")
    market_outputs: Optional[str] = Field(default=None, description="Prior Market agent output")


class ComponentVectorsRef(BaseModel):
    collection: str
    ids: List[str]


class ArchitectDesignResponse(BaseModel):
    run_id: str
    blueprint_ref: str
    component_vectors: ComponentVectorsRef
    quickref_key: str
