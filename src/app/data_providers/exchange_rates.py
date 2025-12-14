from __future__ import annotations

import time
from dataclasses import dataclass

import httpx


@dataclass
class ExchangeRateSnapshot:
    base: str
    rates: dict[str, float]
    fetched_at_epoch_s: float


class ExchangeRateProvider:
    def __init__(self, ttl_s: float = 60 * 60 * 6, timeout_s: float = 2.5) -> None:
        self._ttl_s = ttl_s
        self._timeout_s = timeout_s
        self._cache: dict[str, ExchangeRateSnapshot] = {}

        self._static_rates_usd: dict[str, float] = {
            "USD": 1.0,
            "EUR": 0.92,
            "GBP": 0.79,
            "JPY": 155.0,
            "CAD": 1.36,
            "AUD": 1.51,
        }

    async def get_rates(self, base: str) -> tuple[dict[str, float], bool]:
        """Returns (rates, used_fallback_static).

        Attempts to fetch live rates; on failure returns static rates anchored on USD.
        """

        base = base.upper()
        cached = self._cache.get(base)
        now = time.time()
        if cached and now - cached.fetched_at_epoch_s < self._ttl_s:
            return cached.rates, False

        try:
            # Public, unauthenticated endpoint.
            url = f"https://open.er-api.com/v6/latest/{base}"
            async with httpx.AsyncClient(timeout=self._timeout_s) as client:
                resp = await client.get(url)
                resp.raise_for_status()
                payload = resp.json()
                rates = payload.get("rates")
                if not isinstance(rates, dict):
                    raise ValueError("Unexpected rates payload")
                rates = {k.upper(): float(v) for k, v in rates.items()}
                self._cache[base] = ExchangeRateSnapshot(base=base, rates=rates, fetched_at_epoch_s=now)
                return rates, False
        except Exception:
            # Static fallback uses USD as canonical base.
            if base == "USD":
                return dict(self._static_rates_usd), True

            usd_to = dict(self._static_rates_usd)
            if base not in usd_to:
                # Unknown base; degrade further.
                return {base: 1.0, "USD": 1.0}, True

            base_per_usd = 1.0 / usd_to[base]
            rates: dict[str, float] = {}
            for ccy, per_usd in usd_to.items():
                rates[ccy] = per_usd * base_per_usd
            rates[base] = 1.0
            return rates, True


class CurrencyConverter:
    def __init__(self, provider: ExchangeRateProvider) -> None:
        self._provider = provider

    async def convert(self, amount: float, from_currency: str, to_currency: str) -> tuple[float, bool]:
        from_currency = from_currency.upper()
        to_currency = to_currency.upper()
        if from_currency == to_currency:
            return amount, False

        rates, used_fallback = await self._provider.get_rates(from_currency)
        rate = rates.get(to_currency)
        if not rate:
            # Last-resort: no conversion.
            return amount, True
        return amount * rate, used_fallback
