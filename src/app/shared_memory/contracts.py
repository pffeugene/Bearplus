from __future__ import annotations

from enum import Enum
from typing import Any, Literal

from pydantic import BaseModel, Field


class ProductType(str, Enum):
    """High-level product category used to drive pricing/ad heuristics."""

    saas = "saas"
    mobile_app = "mobile_app"
    ecommerce = "ecommerce"
    content = "content"
    api = "api"
    marketplace = "marketplace"


class TAMData(BaseModel):
    """Market sizing inputs.

    Input requirements:
      - market_size: Total addressable market value in currency units.
      - growth_rate_annual: Expected annual TAM growth as a decimal (e.g., 0.12 for 12%).
    """

    market_size: float = Field(..., gt=0)
    growth_rate_annual: float | None = Field(default=None, ge=0)


class CompetitorPricing(BaseModel):
    """Competitor price reference point.

    Input requirements:
      - currency: ISO 4217 currency code.
      - price_monthly: Monthly price for the closest comparable paid tier.
    """

    name: str
    model: Literal["subscription", "usage_based", "ads", "hybrid"]
    currency: str = Field(..., min_length=3, max_length=3)
    price_monthly: float = Field(..., gt=0)


class UsageMetrics(BaseModel):
    """Observed or estimated usage funnel metrics.

    Input requirements (provide what you have; agent degrades gracefully):
      - mau: Monthly active users.
      - dau: Daily active users.
      - paid_conversion_rate: Fraction of active users converting to paid.
      - arpu_ads_monthly: Observed ads ARPU, if ads already exist.
    """

    mau: int | None = Field(default=None, ge=0)
    dau: int | None = Field(default=None, ge=0)
    paid_conversion_rate: float | None = Field(default=None, ge=0, le=1)
    churn_rate_monthly: float | None = Field(default=None, ge=0, le=1)
    arpu_ads_monthly: float | None = Field(default=None, ge=0)


class MonetizationInput(BaseModel):
    """SharedMemory contract for MonetizationAgent input.

    Required inputs:
      - product_type
      - currency

    Strongly recommended inputs:
      - tam
      - competitor_pricing
      - usage_metrics

    The agent will generate warnings and use conservative defaults when optional data is missing.
    """

    scenario_id: str | None = Field(default=None, description="Caller-provided scenario identifier.")

    product_type: ProductType
    currency: str = Field(..., min_length=3, max_length=3)
    regions: list[str] = Field(default_factory=list, description="ISO country/region codes.")

    tam: TAMData | None = None
    competitor_pricing: list[CompetitorPricing] = Field(default_factory=list)
    usage_metrics: UsageMetrics | None = None

    actual_revenue_by_month: list[float] | None = Field(
        default=None,
        description="Optional: actual monthly revenue (same currency) for accuracy delta metrics.",
    )


class PricingTier(BaseModel):
    name: str
    monthly_price: float
    annual_price: float
    included_units: int | None = None
    overage_price_per_unit: float | None = None


class ModelRecommendation(BaseModel):
    model_type: Literal["subscription", "usage_based", "ads", "hybrid"]
    confidence: float = Field(..., ge=0, le=1)
    rationale: str


class AdPlacementPlan(BaseModel):
    network: str
    placement: str
    expected_cpm: float | None = None
    expected_fill_rate: float | None = None
    compliance_notes: list[str] = Field(default_factory=list)


class RevenueProjection(BaseModel):
    month: int
    revenue_total: float
    revenue_breakdown: dict[str, float] = Field(default_factory=dict)


class RevenueForecast(BaseModel):
    horizon_months: int
    projections: list[RevenueProjection]


class MonetizationOutput(BaseModel):
    """SharedMemory contract for MonetizationAgent output schema."""

    scenario_id: str

    recommended_models: list[ModelRecommendation]
    tiered_pricing_table: list[PricingTier]
    ad_network_plan: list[AdPlacementPlan]
    revenue_forecast: RevenueForecast

    warnings: list[str] = Field(default_factory=list)

    assumptions: dict[str, Any] = Field(
        default_factory=dict,
        description="Potentially sensitive assumptions; should be masked in logs.",
    )
