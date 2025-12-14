from __future__ import annotations

from prometheus_client import Counter, Histogram


MONETIZATION_RECOMMENDATION_LATENCY_S = Histogram(
    "monetization_recommendation_latency_seconds",
    "Time spent producing monetization recommendation and forecast.",
    buckets=(0.05, 0.1, 0.25, 0.5, 1, 2, 5, 10),
)

MONETIZATION_FORECAST_ACCURACY_DELTA = Histogram(
    "monetization_forecast_accuracy_delta",
    "Absolute delta between forecast and actual revenue (when actual provided).",
    buckets=(0, 10, 50, 100, 500, 1_000, 5_000, 10_000, 50_000),
)

MONETIZATION_FALLBACK_FREQUENCY = Counter(
    "monetization_fallback_total",
    "Number of times monetization agent used fallback/degraded behavior.",
    labelnames=("reason",),
)
