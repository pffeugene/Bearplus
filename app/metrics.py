from __future__ import annotations

from prometheus_client import Counter, Histogram

asset_artist_generations_total = Counter(
    "asset_artist_generations_total",
    "Number of asset-artist runs started",
)

asset_artist_errors_total = Counter(
    "asset_artist_errors_total",
    "Number of asset-artist errors by code",
    labelnames=("code",),
)

asset_artist_render_seconds = Histogram(
    "asset_artist_render_seconds",
    "Time spent rendering assets (diffusion)",
    buckets=(0.05, 0.1, 0.25, 0.5, 1, 2, 5, 10, 20),
)
