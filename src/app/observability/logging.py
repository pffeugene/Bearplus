from __future__ import annotations

import json
import logging
from typing import Any


SENSITIVE_KEYS = {
    "assumptions",
    "paid_conversion_rate",
    "churn_rate_monthly",
    "arpu_ads_monthly",
    "overage_price_per_unit",
    "monthly_price",
    "annual_price",
    "price_monthly",
}


def _mask_value(value: Any) -> Any:
    if isinstance(value, (int, float)):
        return "***"
    if isinstance(value, str) and any(ch.isdigit() for ch in value):
        return "***"
    return "***"


def mask_sensitive(obj: Any) -> Any:
    if isinstance(obj, dict):
        masked: dict[str, Any] = {}
        for k, v in obj.items():
            if k in SENSITIVE_KEYS:
                masked[k] = "***"
            else:
                masked[k] = mask_sensitive(v)
        return masked
    if isinstance(obj, list):
        return [mask_sensitive(v) for v in obj]
    return obj


class JsonLogFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }

        scenario_id = getattr(record, "scenario_id", None)
        if scenario_id:
            payload["scenario_id"] = scenario_id

        extra = getattr(record, "extra", None)
        if isinstance(extra, dict):
            payload.update(mask_sensitive(extra))

        if record.exc_info:
            payload["exc_info"] = self.formatException(record.exc_info)

        return json.dumps(payload, ensure_ascii=False)


def configure_json_logging(level: int = logging.INFO) -> None:
    root = logging.getLogger()
    root.handlers.clear()
    handler = logging.StreamHandler()
    handler.setFormatter(JsonLogFormatter())
    root.addHandler(handler)
    root.setLevel(level)
