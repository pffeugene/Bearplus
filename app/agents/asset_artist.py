from __future__ import annotations

import json
import logging
import time
from typing import Any

from pydantic import ValidationError

from app.agents.base import Agent, AgentCapability, AgentError, RetryMixin
from app.diffusion import DiffusionClient
from app.llm import LLMClient
from app.metrics import asset_artist_errors_total, asset_artist_generations_total, asset_artist_render_seconds
from app.notifier import Notifier, ProgressEvent
from app.schemas.asset_artist import (
    AssetArtistRunRequest,
    AssetManifest,
    AssetSpec,
    PaletteReference,
)
from app.shared_memory import SharedMemory
from app.storage import ObjectStorage, make_data_uri_png, stable_key

logger = logging.getLogger(__name__)


def _extract_json(text: str) -> str:
    text = text.strip()
    if text.startswith("```"):
        # remove code fences
        text = text.strip("`")
        text = text.split("\n", 1)[-1]
    start = text.find("{")
    end = text.rfind("}")
    if start == -1 or end == -1 or end <= start:
        raise ValueError("LLM output did not contain JSON object")
    return text[start : end + 1]


class AssetArtistAgent(Agent, RetryMixin):
    name = "asset-artist"
    capabilities = [
        AgentCapability(
            key="assets.generate",
            description="Generate icon/logo/illustration briefs and (optionally) render placeholders",
        )
    ]

    def __init__(
        self,
        *,
        llm: LLMClient,
        diffusion: DiffusionClient | None,
        storage: ObjectStorage,
        shared_memory: SharedMemory,
        notifier: Notifier | None = None,
    ) -> None:
        self._llm = llm
        self._diffusion = diffusion
        self._storage = storage
        self._shared_memory = shared_memory
        self._notifier = notifier

    async def _notify(self, task_id: str, progress: float, message: str | None = None) -> None:
        if self._notifier is None:
            return
        await self._notifier.publish(ProgressEvent(task_id=task_id, progress=progress, message=message))

    async def run(self, *, task_id: str, request: AssetArtistRunRequest) -> AssetManifest:
        asset_artist_generations_total.inc()
        await self._notify(task_id, 0.05, "starting")

        palette: PaletteReference | None = None
        if request.palette_ref:
            raw = await self._shared_memory.get(f"palette:{request.palette_ref}")
            if raw:
                try:
                    palette = PaletteReference.model_validate(raw)
                except ValidationError:
                    logger.warning("invalid palette in shared memory", extra={"paletteRef": request.palette_ref})

        system_prompt = _SYSTEM_PROMPT
        user_prompt = _build_user_prompt(request=request, palette=palette)

        await self._notify(task_id, 0.15, "planning assets")

        async def llm_call() -> object:
            return await self._llm.complete(system_prompt=system_prompt, user_prompt=user_prompt, temperature=0.2)

        try:
            llm_text = await self._with_retry(llm_call, attempts=3)
            assert isinstance(llm_text, str)
            manifest = _parse_manifest(task_id=task_id, llm_text=llm_text)
        except Exception as e:
            asset_artist_errors_total.labels(code="llm_plan_failed").inc()
            raise AgentError(f"asset planning failed: {e}") from e

        await self._notify(task_id, 0.35, "planned")

        warnings: list[str] = list(manifest.warnings)
        rendered_assets: list[AssetSpec] = []

        for idx, asset in enumerate(manifest.assets):
            step_base = 0.35
            step_span = 0.6
            progress = step_base + step_span * (idx / max(1, len(manifest.assets)))
            await self._notify(task_id, progress, f"rendering {asset.asset_id}")

            if not request.render_binaries or self._diffusion is None:
                rendered_assets.append(asset)
                continue

            size_px = asset.generation_params.size_px if asset.generation_params and asset.generation_params.size_px else 512

            async def render_call() -> object:
                assert self._diffusion is not None
                start = time.monotonic()
                try:
                    data = await self._diffusion.render_png(prompt=asset.generation_prompt, size_px=size_px)
                finally:
                    asset_artist_render_seconds.observe(time.monotonic() - start)
                return data

            try:
                data = await self._with_retry(render_call, attempts=2)
                assert isinstance(data, (bytes, bytearray))
                key = f"assets/{task_id}/{stable_key(task_id, asset.asset_id)}.png"
                uri = await self._storage.put_bytes(key=key, data=bytes(data), content_type="image/png")

                rendered_assets.append(
                    asset.model_copy(
                        update={
                            "cdn_uri": uri,
                            "placeholder_base64": make_data_uri_png(bytes(data)),
                        }
                    )
                )

                logger.info(
                    "asset rendered",
                    extra={"taskId": task_id, "assetId": asset.asset_id, "cdnUri": uri},
                )
            except Exception as e:
                asset_artist_errors_total.labels(code="render_failed").inc()
                warnings.append(f"render failed for {asset.asset_id}: {e}")
                rendered_assets.append(asset)

        final_manifest = manifest.model_copy(update={"assets": rendered_assets, "warnings": warnings})
        await self._shared_memory.set(f"asset-manifest:{task_id}", final_manifest.model_dump(by_alias=True))
        await self._notify(task_id, 1.0, "done")
        return final_manifest


_SYSTEM_PROMPT = """You are an expert brand and UI asset art director.
You convert project briefs and UI specs into a structured asset manifest for downstream generation.

Return STRICT JSON only (no markdown), with this schema:
{
  \"taskId\": string,
  \"assets\": [
    {
      \"assetId\": string,
      \"type\": \"icon\" | \"logo\" | \"illustration\",
      \"usageContext\": string,
      \"generationPrompt\": string,
      \"description\": string,
      \"generationParams\": {\"style\": string, \"aspectRatio\": string, \"sizePx\": number}
    }
  ],
  \"warnings\": [string]
}

Guidelines:
- Use concise, high-signal prompts for diffusion models.
- Incorporate brand keywords and palette colors if provided.
- Ensure assetIds are unique and stable-like (kebab-case).
- Prefer 2-6 assets total.

Example (abbreviated):
{
  \"taskId\": \"T\",
  \"assets\": [
    {
      \"assetId\": \"app-icon\",
      \"type\": \"icon\",
      \"usageContext\": \"iOS/Android app icon\",
      \"generationPrompt\": \"Flat vector icon of a leaf shaped like a shield, minimal, brand green #22c55e\",
      \"description\": \"A minimal protective leaf mark\",
      \"generationParams\": {\"style\": \"flat vector\", \"aspectRatio\": \"1:1\", \"sizePx\": 1024}
    }
  ],
  \"warnings\": []
}
"""


def _build_user_prompt(*, request: AssetArtistRunRequest, palette: PaletteReference | None) -> str:
    palette_section = "(none)"
    if palette is not None:
        palette_section = f"{palette.name}: {', '.join(palette.hex_colors)}"

    platforms = ", ".join([p.value for p in request.platform_targets]) if request.platform_targets else "(unspecified)"
    keywords = ", ".join(request.brand_keywords) if request.brand_keywords else "(none)"

    ui_specs = request.ui_specs or "(none)"

    return (
        "Create an asset manifest for the following project.\n\n"
        f"Project brief:\n{request.project_brief}\n\n"
        f"UI specs:\n{ui_specs}\n\n"
        f"Brand keywords: {keywords}\n"
        f"Palette: {palette_section}\n"
        f"Platform targets: {platforms}\n\n"
        "Return JSON strictly following the schema."
    )


def _parse_manifest(*, task_id: str, llm_text: str) -> AssetManifest:
    raw_json = _extract_json(llm_text)
    data: dict[str, Any] = json.loads(raw_json)

    # task id is owned by orchestrator; overwrite any LLM-provided value.
    data["taskId"] = task_id

    try:
        return AssetManifest.model_validate(data)
    except ValidationError as e:
        raise ValueError(f"invalid manifest: {e}") from e
