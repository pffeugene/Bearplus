from __future__ import annotations

from enum import Enum
from typing import Any

from pydantic import BaseModel, Field

from app.schemas.shared import PlatformTarget, Status


class AssetType(str, Enum):
    icon = "icon"
    logo = "logo"
    illustration = "illustration"


class PaletteReference(BaseModel):
    name: str
    hex_colors: list[str] = Field(alias="hexColors")

    model_config = {"populate_by_name": True}


class AssetGenerationParams(BaseModel):
    style: str | None = None
    aspect_ratio: str | None = Field(default=None, alias="aspectRatio")
    size_px: int | None = Field(default=None, alias="sizePx")
    extra: dict[str, Any] = Field(default_factory=dict)

    model_config = {"populate_by_name": True}


class AssetSpec(BaseModel):
    asset_id: str = Field(alias="assetId")
    type: AssetType
    usage_context: str = Field(alias="usageContext")
    generation_prompt: str = Field(alias="generationPrompt")
    description: str | None = None
    cdn_uri: str | None = Field(default=None, alias="cdnUri")
    placeholder_base64: str | None = Field(default=None, alias="placeholderBase64")
    generation_params: AssetGenerationParams | None = Field(default=None, alias="generationParams")

    model_config = {"populate_by_name": True}


class AssetManifest(BaseModel):
    task_id: str = Field(alias="taskId")
    assets: list[AssetSpec]
    warnings: list[str] = Field(default_factory=list)

    model_config = {"populate_by_name": True}


class AssetArtistRunRequest(BaseModel):
    project_brief: str = Field(alias="projectBrief")
    ui_specs: str | None = Field(default=None, alias="uiSpecs")
    brand_keywords: list[str] = Field(default_factory=list, alias="brandKeywords")
    platform_targets: list[PlatformTarget] = Field(default_factory=list, alias="platformTargets")

    # reference into SharedMemory (optional)
    palette_ref: str | None = Field(default=None, alias="paletteRef")

    # if true, attempt to generate image bytes and include placeholders
    render_binaries: bool = Field(default=True, alias="renderBinaries")

    model_config = {"populate_by_name": True}


class AssetArtistRunResponse(BaseModel):
    task_id: str = Field(alias="taskId")

    model_config = {"populate_by_name": True}


class AssetArtistResult(BaseModel):
    task_id: str = Field(alias="taskId")
    status: Status
    progress: float = 0.0
    message: str | None = None
    manifest: AssetManifest | None = None
    error: str | None = None

    model_config = {"populate_by_name": True}
