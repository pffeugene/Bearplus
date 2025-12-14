# UI Designer Agent API Documentation

## Base URL
```
http://localhost:8000
```

## Authentication
Currently, no authentication is required. In production, implement API keys or OAuth2.

## Endpoints

### Health Check

**GET** `/health`

Check if the service is running.

**Response:**
```json
{
  "status": "healthy",
  "service": "ui-designer-agent"
}
```

---

### Run UI Designer Agent

**POST** `/agents/ui-designer/run`

Execute the UI Designer Agent to generate UI specifications.

**Request Body:**
```json
{
  "input": {
    "product_vision": "A modern e-commerce platform for sustainable products",
    "personas": [
      {
        "name": "Eco-conscious Emma",
        "age": 32,
        "goals": ["Find sustainable products", "Track environmental impact"]
      }
    ],
    "platform_constraints": {
      "platform": "web",
      "responsive": true,
      "accessibility": "WCAG 2.1 AA"
    },
    "brand_guidelines": {
      "primary_color": "#2E7D32",
      "font_family": "Inter"
    }
  },
  "idempotency_token": "optional-unique-token-123"
}
```

**Response (202 Accepted):**
```json
{
  "task_id": "550e8400-e29b-41d4-a716-446655440000",
  "status": "completed",
  "output": {
    "colors": [
      {
        "name": "primary",
        "hex": "#2E7D32",
        "usage": "Primary actions and CTAs"
      }
    ],
    "layout_hierarchy": [
      {
        "id": "root",
        "type": "container",
        "children": ["header", "main", "footer"],
        "properties": {
          "width": "100%",
          "display": "flex"
        }
      }
    ],
    "components": [
      {
        "name": "Button",
        "type": "button",
        "variants": ["primary", "secondary", "outline"],
        "props": {
          "size": "medium",
          "disabled": false
        }
      }
    ],
    "metadata": {
      "version": "1.0",
      "generated_at": "2024-01-01T12:00:00Z"
    }
  },
  "error": null,
  "created_at": "2024-01-01T12:00:00Z",
  "completed_at": "2024-01-01T12:00:05Z",
  "used_fallback": false
}
```

**Idempotency:**
If you provide an `idempotency_token`, subsequent requests with the same token will return the same task result without re-executing the agent.

---

### Get Task Status

**GET** `/agents/ui-designer/{task_id}`

Retrieve the status and results of a previously submitted task.

**Path Parameters:**
- `task_id` (string, required): The unique task identifier returned from the run endpoint

**Response (200 OK):**
```json
{
  "task_id": "550e8400-e29b-41d4-a716-446655440000",
  "status": "completed",
  "output": { ... },
  "error": null,
  "created_at": "2024-01-01T12:00:00Z",
  "completed_at": "2024-01-01T12:00:05Z",
  "used_fallback": false
}
```

**Response (404 Not Found):**
```json
{
  "detail": "Task 550e8400-e29b-41d4-a716-446655440000 not found"
}
```

---

### Get Agent Registry

**GET** `/agents/registry`

List all available agents and their configurations.

**Response:**
```json
{
  "ui_designer": {
    "description": "UI Designer Agent that produces color palettes, layout specs, and component inventories",
    "inputs": {
      "product_vision": "string (required) - Product vision statement",
      "personas": "array (required) - Target user personas",
      "platform_constraints": "object (optional) - Platform-specific constraints",
      "brand_guidelines": "object (optional) - Brand guidelines"
    },
    "outputs": {
      "colors": "array - Color palette specifications",
      "layout_hierarchy": "array - Layout structure tree",
      "components": "array - Component inventory with variants",
      "metadata": "object - Additional metadata"
    },
    "capabilities": [
      "color_palette_generation",
      "layout_design",
      "component_specification",
      "fallback_templates"
    ],
    "version": "1.0.0"
  }
}
```

---

### Prometheus Metrics

**GET** `/metrics`

Retrieve Prometheus-formatted metrics.

**Response:**
```
# HELP ui_designer_requests_total Total number of UI designer agent requests
# TYPE ui_designer_requests_total counter
ui_designer_requests_total{status="success"} 42.0
ui_designer_requests_total{status="error"} 3.0

# HELP ui_designer_duration_seconds Duration of UI designer agent execution in seconds
# TYPE ui_designer_duration_seconds histogram
ui_designer_duration_seconds_bucket{le="0.1"} 0.0
ui_designer_duration_seconds_bucket{le="0.5"} 5.0
...
```

## Status Codes

- `200 OK` - Request successful
- `202 Accepted` - Task accepted and processing
- `404 Not Found` - Resource not found
- `422 Unprocessable Entity` - Validation error
- `500 Internal Server Error` - Server error

## Error Responses

All errors follow this format:

```json
{
  "error": "Error type",
  "details": [...]
}
```

## Graceful Degradation

If the LLM or SharedMemory is unavailable, the agent automatically falls back to approved templates. Check the `used_fallback` field in the response to determine if fallback was used.

## Metrics Available

- `ui_designer_requests_total` - Counter of total requests by status
- `ui_designer_duration_seconds` - Histogram of execution duration
- `ui_designer_fallback_usage_total` - Counter of fallback template usage
- `ui_designer_active_tasks` - Gauge of currently active tasks
- `ui_designer_llm_failures_total` - Counter of LLM failures
- `ui_designer_shared_memory_failures_total` - Counter of SharedMemory failures
- `ui_designer_validation_errors_total` - Counter of validation errors

## OpenTelemetry Tracing

All requests are traced with OpenTelemetry. Span attributes include:
- `agent.name` - Name of the agent
- `agent.status` - Execution status
- `api.task_id` - Task identifier
- `used_fallback` - Whether fallback was used
- `llm.success` - LLM call success status
