from prometheus_client import Counter, Histogram, Gauge


ui_designer_requests_total = Counter(
    "ui_designer_requests_total",
    "Total number of UI designer agent requests",
    ["status"]
)

ui_designer_duration_seconds = Histogram(
    "ui_designer_duration_seconds",
    "Duration of UI designer agent execution in seconds",
    buckets=[0.1, 0.5, 1.0, 2.0, 5.0, 10.0, 30.0, 60.0]
)

ui_designer_fallback_usage_total = Counter(
    "ui_designer_fallback_usage_total",
    "Total number of times fallback template was used"
)

ui_designer_active_tasks = Gauge(
    "ui_designer_active_tasks",
    "Number of currently active UI designer tasks"
)

ui_designer_llm_failures_total = Counter(
    "ui_designer_llm_failures_total",
    "Total number of LLM failures"
)

ui_designer_shared_memory_failures_total = Counter(
    "ui_designer_shared_memory_failures_total",
    "Total number of SharedMemory failures"
)

ui_designer_validation_errors_total = Counter(
    "ui_designer_validation_errors_total",
    "Total number of validation errors"
)
