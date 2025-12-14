import pytest
from src.metrics.prometheus import (
    ui_designer_requests_total,
    ui_designer_duration_seconds,
    ui_designer_fallback_usage_total,
    ui_designer_active_tasks,
    ui_designer_llm_failures_total,
    ui_designer_shared_memory_failures_total,
    ui_designer_validation_errors_total
)


def test_metrics_are_defined():
    assert ui_designer_requests_total is not None
    assert ui_designer_duration_seconds is not None
    assert ui_designer_fallback_usage_total is not None
    assert ui_designer_active_tasks is not None
    assert ui_designer_llm_failures_total is not None
    assert ui_designer_shared_memory_failures_total is not None
    assert ui_designer_validation_errors_total is not None


def test_counter_increments():
    initial = ui_designer_fallback_usage_total._value._value
    ui_designer_fallback_usage_total.inc()
    assert ui_designer_fallback_usage_total._value._value == initial + 1


def test_gauge_operations():
    initial = ui_designer_active_tasks._value._value
    ui_designer_active_tasks.inc()
    assert ui_designer_active_tasks._value._value == initial + 1
    ui_designer_active_tasks.dec()
    assert ui_designer_active_tasks._value._value == initial


def test_histogram_observes():
    ui_designer_duration_seconds.observe(1.5)
    assert ui_designer_duration_seconds._sum._value > 0


def test_counter_with_labels():
    ui_designer_requests_total.labels(status="success").inc()
    ui_designer_requests_total.labels(status="error").inc()
