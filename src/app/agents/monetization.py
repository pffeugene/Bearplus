from __future__ import annotations

import logging
import math
import time
import uuid
from dataclasses import dataclass
from typing import Any

from app.agents.llm import LLMClient
from app.data_providers.competitor_pricing import CompetitorPricingProvider
from app.data_providers.exchange_rates import CurrencyConverter
from app.observability.metrics import (
    MONETIZATION_FALLBACK_FREQUENCY,
    MONETIZATION_FORECAST_ACCURACY_DELTA,
    MONETIZATION_RECOMMENDATION_LATENCY_S,
)
from app.shared_memory.contracts import (
    AdPlacementPlan,
    CompetitorPricing,
    ModelRecommendation,
    MonetizationInput,
    MonetizationOutput,
    PricingTier,
    ProductType,
    RevenueForecast,
    RevenueProjection,
)

logger = logging.getLogger(__name__)


def _regulatory_notes(regions: list[str]) -> list[str]:
    notes: list[str] = []
    regions_upper = {r.upper() for r in regions}
    eu_markers = {"EU", "EEA"}
    if regions_upper & eu_markers or any(r in regions_upper for r in {"DE", "FR", "ES", "IT", "NL", "SE"}):
        notes.append("GDPR: require consent management and limit personalized ads without opt-in.")
    if any(r in regions_upper for r in {"US-CA", "CA", "CALIFORNIA"}):
        notes.append("CCPA/CPRA: provide 'Do Not Sell/Share' controls for ad targeting.")
    return notes


def _default_conversion_rate(product_type: ProductType) -> float:
    return {
        ProductType.saas: 0.04,
        ProductType.api: 0.03,
        ProductType.mobile_app: 0.015,
        ProductType.content: 0.01,
        ProductType.marketplace: 0.02,
        ProductType.ecommerce: 0.025,
    }[product_type]


def _default_churn_rate(product_type: ProductType) -> float:
    return {
        ProductType.saas: 0.04,
        ProductType.api: 0.05,
        ProductType.mobile_app: 0.08,
        ProductType.content: 0.06,
        ProductType.marketplace: 0.05,
        ProductType.ecommerce: 0.07,
    }[product_type]


def _round_price(amount: float) -> float:
    if amount <= 0:
        return 0.0
    # Bias towards psychological pricing without being overly clever.
    if amount < 10:
        return round(amount, 2)
    if amount < 100:
        return round(amount) - 0.01
    return round(amount / 5) * 5 - 0.01


@dataclass
class MonetizationAgentDeps:
    llm: LLMClient
    competitor_provider: CompetitorPricingProvider
    currency_converter: CurrencyConverter


class MonetizationAgent:
    name = "monetization"

    def __init__(self, deps: MonetizationAgentDeps) -> None:
        self._deps = deps

    def _prompt(self, input_data: MonetizationInput, competitors: list[CompetitorPricing]) -> str:
        # Deterministic prompt template. Caller-supplied scenario_id is preserved.
        return (
            "You are a monetization strategist. Produce JSON only with keys: "
            "recommended_models, tiered_pricing_table, ad_network_plan, assumptions. "
            f"ProductType={input_data.product_type.value}. Currency={input_data.currency}. "
            f"Regions={','.join(input_data.regions) or 'N/A'}. "
            f"TAM={input_data.tam.model_dump() if input_data.tam else 'N/A'}. "
            f"Usage={input_data.usage_metrics.model_dump() if input_data.usage_metrics else 'N/A'}. "
            f"Competitors={[c.model_dump() for c in competitors]}. "
            "Constraints: be conservative; avoid illegal pricing; include at least 3 tiers."
        )

    async def run(self, input_data: MonetizationInput, overseer_notes: list[str] | None = None) -> MonetizationOutput:
        start = time.perf_counter()
        scenario_id = input_data.scenario_id or str(uuid.uuid4())
        warnings: list[str] = []
        used_any_fallback = False

        competitors = list(input_data.competitor_pricing)
        if not competitors:
            fetched, used_fallback = await self._deps.competitor_provider.get_for_product(input_data.product_type)
            competitors = fetched
            if used_fallback:
                MONETIZATION_FALLBACK_FREQUENCY.labels(reason="competitor_pricing_provider").inc()
                used_any_fallback = True
            if not competitors:
                warnings.append("No competitor pricing provided or available; using heuristic pricing anchors.")
                MONETIZATION_FALLBACK_FREQUENCY.labels(reason="competitor_pricing_missing").inc()
                used_any_fallback = True

        competitors_converted: list[CompetitorPricing] = []
        for c in competitors:
            price_converted, used_fallback = await self._deps.currency_converter.convert(
                c.price_monthly, c.currency, input_data.currency
            )
            if used_fallback:
                MONETIZATION_FALLBACK_FREQUENCY.labels(reason="currency_conversion").inc()
                used_any_fallback = True
            competitors_converted.append(
                CompetitorPricing(
                    name=c.name,
                    model=c.model,
                    currency=input_data.currency,
                    price_monthly=price_converted,
                )
            )

        llm_payload: dict[str, Any] | None = None
        prompt = self._prompt(input_data, competitors_converted)
        try:
            llm_text = await self._deps.llm.complete(prompt)
            # Must be JSON.
            import json

            llm_payload = json.loads(llm_text)
        except Exception as e:
            warnings.append(f"LLM unavailable or invalid response; falling back to deterministic heuristics. ({type(e).__name__})")
            MONETIZATION_FALLBACK_FREQUENCY.labels(reason="llm_unavailable").inc()
            used_any_fallback = True

        recommended_models = self._build_model_recommendations(input_data, competitors_converted, llm_payload, overseer_notes)
        pricing_table, assumptions_pricing = self._build_pricing_table(input_data, competitors_converted, llm_payload)
        ad_plan = self._build_ad_plan(input_data)

        forecast, assumptions_forecast = self._build_forecast(input_data, pricing_table)

        assumptions: dict[str, Any] = {}
        assumptions.update(assumptions_pricing)
        assumptions.update(assumptions_forecast)

        if used_any_fallback:
            assumptions["degraded_mode"] = True

        out = MonetizationOutput(
            scenario_id=scenario_id,
            recommended_models=recommended_models,
            tiered_pricing_table=pricing_table,
            ad_network_plan=ad_plan,
            revenue_forecast=forecast,
            warnings=warnings,
            assumptions=assumptions,
        )

        if input_data.actual_revenue_by_month:
            try:
                actual = input_data.actual_revenue_by_month
                pred = [p.revenue_total for p in out.revenue_forecast.projections[: len(actual)]]
                delta = abs(sum(pred) - sum(actual))
                MONETIZATION_FORECAST_ACCURACY_DELTA.observe(delta)
            except Exception:
                MONETIZATION_FALLBACK_FREQUENCY.labels(reason="accuracy_delta_failed").inc()

        duration = time.perf_counter() - start
        MONETIZATION_RECOMMENDATION_LATENCY_S.observe(duration)

        logger.info(
            "monetization_recommendation_completed",
            extra={
                "scenario_id": scenario_id,
                "extra": {
                    "product_type": input_data.product_type.value,
                    "currency": input_data.currency,
                    "regions": input_data.regions,
                    "warnings": warnings,
                    "recommended_models": [m.model_dump() for m in recommended_models],
                    "tier_count": len(pricing_table),
                    "fallback": used_any_fallback,
                },
            },
        )

        return out

    def _build_model_recommendations(
        self,
        input_data: MonetizationInput,
        competitors: list[CompetitorPricing],
        llm_payload: dict[str, Any] | None,
        overseer_notes: list[str] | None,
    ) -> list[ModelRecommendation]:
        if llm_payload and isinstance(llm_payload.get("recommended_models"), list):
            try:
                return [ModelRecommendation.model_validate(x) for x in llm_payload["recommended_models"]]
            except Exception:
                MONETIZATION_FALLBACK_FREQUENCY.labels(reason="llm_models_parse").inc()

        default = {
            ProductType.saas: ["subscription"],
            ProductType.api: ["usage_based", "subscription"],
            ProductType.mobile_app: ["hybrid", "subscription"],
            ProductType.content: ["ads", "subscription"],
            ProductType.marketplace: ["hybrid"],
            ProductType.ecommerce: ["hybrid"],
        }[input_data.product_type]

        if competitors and any(c.model == "ads" for c in competitors) and "ads" not in default:
            default.append("ads")

        notes = "Heuristic recommendation based on product type and competitor anchors."
        if overseer_notes:
            notes += " Overseer notes considered."

        out: list[ModelRecommendation] = []
        for idx, model in enumerate(default):
            out.append(ModelRecommendation(model_type=model, confidence=max(0.55 - idx * 0.05, 0.4), rationale=notes))
        return out

    def _build_pricing_table(
        self,
        input_data: MonetizationInput,
        competitors: list[CompetitorPricing],
        llm_payload: dict[str, Any] | None,
    ) -> tuple[list[PricingTier], dict[str, Any]]:
        if llm_payload and isinstance(llm_payload.get("tiered_pricing_table"), list):
            try:
                tiers = [PricingTier.model_validate(x) for x in llm_payload["tiered_pricing_table"]]
                if len(tiers) >= 3:
                    return tiers, {"pricing_source": "llm"}
            except Exception:
                MONETIZATION_FALLBACK_FREQUENCY.labels(reason="llm_pricing_parse").inc()

        # Anchor off median competitor monthly price.
        anchor = 25.0
        if competitors:
            anchor = sorted([c.price_monthly for c in competitors])[len(competitors) // 2]

        if input_data.product_type == ProductType.mobile_app:
            anchor = min(anchor, 9.99)
        if input_data.product_type == ProductType.api:
            anchor = max(anchor, 49.0)

        starter = _round_price(anchor * 0.7)
        pro = _round_price(anchor * 1.2)
        business = _round_price(anchor * 2.2)

        tiers = [
            PricingTier(name="Starter", monthly_price=starter, annual_price=_round_price(starter * 10)),
            PricingTier(name="Pro", monthly_price=pro, annual_price=_round_price(pro * 10)),
            PricingTier(name="Business", monthly_price=business, annual_price=_round_price(business * 10)),
        ]

        # Usage-based shaping for API products.
        if input_data.product_type == ProductType.api:
            tiers[0].included_units = 100_000
            tiers[0].overage_price_per_unit = round(starter / tiers[0].included_units, 6)
            tiers[1].included_units = 500_000
            tiers[1].overage_price_per_unit = round(pro / tiers[1].included_units, 6)
            tiers[2].included_units = 2_000_000
            tiers[2].overage_price_per_unit = round(business / tiers[2].included_units, 6)

        return tiers, {"pricing_source": "heuristic", "competitor_anchor_monthly": anchor}

    def _build_ad_plan(self, input_data: MonetizationInput) -> list[AdPlacementPlan]:
        notes = _regulatory_notes(input_data.regions)
        if input_data.product_type in {ProductType.content, ProductType.mobile_app}:
            return [
                AdPlacementPlan(
                    network="Google Ad Manager",
                    placement="banner",
                    expected_cpm=2.5,
                    expected_fill_rate=0.85,
                    compliance_notes=list(notes),
                ),
                AdPlacementPlan(
                    network="AppLovin",
                    placement="interstitial",
                    expected_cpm=6.0,
                    expected_fill_rate=0.7,
                    compliance_notes=list(notes),
                ),
            ]
        return [
            AdPlacementPlan(
                network="Google Ad Manager",
                placement="native",
                expected_cpm=3.5,
                expected_fill_rate=0.75,
                compliance_notes=list(notes),
            )
        ]

    def _build_forecast(self, input_data: MonetizationInput, tiers: list[PricingTier]) -> tuple[RevenueForecast, dict[str, Any]]:
        horizon = 12
        mau = input_data.usage_metrics.mau if input_data.usage_metrics and input_data.usage_metrics.mau else None
        if mau is None or mau == 0:
            # Use TAM if MAU is missing.
            if input_data.tam:
                mau = max(int(input_data.tam.market_size / 10_000), 500)
                MONETIZATION_FALLBACK_FREQUENCY.labels(reason="mau_from_tam").inc()
            else:
                mau = 1_000
                MONETIZATION_FALLBACK_FREQUENCY.labels(reason="mau_default").inc()

        conversion_rate = (
            input_data.usage_metrics.paid_conversion_rate
            if input_data.usage_metrics and input_data.usage_metrics.paid_conversion_rate is not None
            else _default_conversion_rate(input_data.product_type)
        )
        churn = (
            input_data.usage_metrics.churn_rate_monthly
            if input_data.usage_metrics and input_data.usage_metrics.churn_rate_monthly is not None
            else _default_churn_rate(input_data.product_type)
        )

        if not tiers:
            tiers = [PricingTier(name="Pro", monthly_price=25.0, annual_price=250.0)]

        # Assume paid users skew towards middle tier.
        mid = tiers[min(1, len(tiers) - 1)]
        price = max(mid.monthly_price, 1.0)

        paid_users_m0 = max(int(mau * conversion_rate), 1)

        projections: list[RevenueProjection] = []
        paid_users = float(paid_users_m0)
        for month in range(1, horizon + 1):
            paid_users *= 1.0 - churn
            paid_users = max(paid_users, 0.0)

            subscription_revenue = paid_users * price
            ads_revenue = 0.0
            if input_data.product_type in {ProductType.content, ProductType.mobile_app}:
                arpu_ads = (
                    input_data.usage_metrics.arpu_ads_monthly
                    if input_data.usage_metrics and input_data.usage_metrics.arpu_ads_monthly is not None
                    else 0.35
                )
                ads_revenue = mau * arpu_ads

            total = subscription_revenue + ads_revenue
            projections.append(
                RevenueProjection(
                    month=month,
                    revenue_total=float(round(total, 2)),
                    revenue_breakdown={
                        "subscription": float(round(subscription_revenue, 2)),
                        "ads": float(round(ads_revenue, 2)),
                    },
                )
            )

        # Guard against negative or non-finite.
        for p in projections:
            if not math.isfinite(p.revenue_total) or p.revenue_total < 0:
                p.revenue_total = 0.0
                p.revenue_breakdown = {}

        return RevenueForecast(horizon_months=horizon, projections=projections), {
            "forecast_horizon_months": horizon,
            "mau": mau,
            "paid_conversion_rate": conversion_rate,
            "churn_rate_monthly": churn,
            "assumed_paid_tier": mid.name,
        }
