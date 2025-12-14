from __future__ import annotations

import pytest

from app.agents.llm import StaticJsonLLMClient
from app.agents.monetization import MonetizationAgent, MonetizationAgentDeps
from app.data_providers.competitor_pricing import CompetitorPricingProvider
from app.data_providers.exchange_rates import CurrencyConverter, ExchangeRateProvider
from app.shared_memory.contracts import CompetitorPricing, MonetizationInput, ProductType, UsageMetrics


class StaticRateProvider(ExchangeRateProvider):
    async def get_rates(self, base: str):  # type: ignore[override]
        _ = base
        return {"USD": 1.0, "EUR": 1.0}, True


@pytest.mark.asyncio
async def test_pricing_table_generation_anchors_to_competitors() -> None:
    llm = StaticJsonLLMClient(payload={})
    provider = CompetitorPricingProvider()
    converter = CurrencyConverter(StaticRateProvider())
    agent = MonetizationAgent(MonetizationAgentDeps(llm=llm, competitor_provider=provider, currency_converter=converter))

    input_data = MonetizationInput(
        product_type=ProductType.saas,
        currency="USD",
        competitor_pricing=[
            CompetitorPricing(name="c1", model="subscription", currency="USD", price_monthly=10.0),
            CompetitorPricing(name="c2", model="subscription", currency="USD", price_monthly=50.0),
            CompetitorPricing(name="c3", model="subscription", currency="USD", price_monthly=30.0),
        ],
        usage_metrics=UsageMetrics(mau=10_000, paid_conversion_rate=0.05, churn_rate_monthly=0.02),
        regions=["US"],
    )

    out = await agent.run(input_data)

    assert out.tiered_pricing_table[0].name == "Starter"
    assert len(out.tiered_pricing_table) >= 3

    # Median competitor = 30, so starter should be ~21.
    assert 15.0 <= out.tiered_pricing_table[0].monthly_price <= 25.0


@pytest.mark.asyncio
async def test_forecast_uses_usage_metrics_and_is_12_months() -> None:
    llm = StaticJsonLLMClient(payload={})
    provider = CompetitorPricingProvider()
    converter = CurrencyConverter(StaticRateProvider())
    agent = MonetizationAgent(MonetizationAgentDeps(llm=llm, competitor_provider=provider, currency_converter=converter))

    input_data = MonetizationInput(
        product_type=ProductType.content,
        currency="USD",
        competitor_pricing=[],
        usage_metrics=UsageMetrics(mau=20_000, paid_conversion_rate=0.02, churn_rate_monthly=0.05, arpu_ads_monthly=0.4),
        regions=["EU"],
    )

    out = await agent.run(input_data)

    assert out.revenue_forecast.horizon_months == 12
    assert len(out.revenue_forecast.projections) == 12
    assert out.ad_network_plan[0].compliance_notes, "EU should trigger GDPR note"
