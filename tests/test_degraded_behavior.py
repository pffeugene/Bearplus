from __future__ import annotations

import pytest

from app.agents.llm import LLMClient
from app.agents.monetization import MonetizationAgent, MonetizationAgentDeps
from app.data_providers.competitor_pricing import CompetitorPricingProvider
from app.data_providers.exchange_rates import CurrencyConverter, ExchangeRateProvider
from app.shared_memory.contracts import MonetizationInput, ProductType


class FailingLLM(LLMClient):
    async def complete(self, prompt: str) -> str:
        _ = prompt
        raise RuntimeError("LLM down")


class StaticRateProvider(ExchangeRateProvider):
    async def get_rates(self, base: str):  # type: ignore[override]
        _ = base
        return {"USD": 1.0}, True


@pytest.mark.asyncio
async def test_degraded_mode_when_data_incomplete_and_llm_fails() -> None:
    agent = MonetizationAgent(
        MonetizationAgentDeps(
            llm=FailingLLM(),
            competitor_provider=CompetitorPricingProvider(
                external_url="http://localhost:9/does-not-exist",
                timeout_s=0.05,
            ),
            currency_converter=CurrencyConverter(StaticRateProvider()),
        )
    )

    input_data = MonetizationInput(product_type=ProductType.saas, currency="USD")
    out = await agent.run(input_data)

    assert out.warnings, "Should warn when competitor pricing missing and LLM fails"
    assert out.assumptions.get("degraded_mode") is True
    assert len(out.tiered_pricing_table) >= 3
