from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import httpx

from app.shared_memory.contracts import CompetitorPricing, ProductType


class CompetitorPricingProvider:
    def __init__(
        self,
        dataset_path: Path | None = None,
        external_url: str | None = None,
        timeout_s: float = 2.5,
    ) -> None:
        self._dataset_path = dataset_path or Path(__file__).resolve().parents[1] / "data" / "competitor_pricing.json"
        self._external_url = external_url
        self._timeout_s = timeout_s

    async def get_for_product(self, product_type: ProductType) -> tuple[list[CompetitorPricing], bool]:
        """Returns (competitors, used_fallback).

        If external_url is configured and reachable, it is used first.
        On failure, falls back to the local JSON dataset.
        """

        if self._external_url:
            try:
                async with httpx.AsyncClient(timeout=self._timeout_s) as client:
                    resp = await client.get(self._external_url)
                    resp.raise_for_status()
                    payload: Any = resp.json()
                    items = payload.get(product_type.value, [])
                    return [CompetitorPricing.model_validate(i) for i in items], False
            except Exception:
                pass

        data = json.loads(self._dataset_path.read_text(encoding="utf-8"))
        items = data.get(product_type.value, [])
        return [CompetitorPricing.model_validate(i) for i in items], True
