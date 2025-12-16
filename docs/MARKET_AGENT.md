# Market Analyst Agent Documentation

## Overview

The Market Analyst Agent is a sophisticated AI-powered agent that orchestrates market research tasks using LangChain/LangGraph with Ollama models. It provides comprehensive market analysis including trend analysis, competitor research, and niche discovery.

## Architecture

### Components

1. **Market Analyst Agent** (`metadevdroid.agents.market.MarketAnalystAgent`)
   - Extends `BaseAgent` for common agent functionality
   - Orchestrates multiple analysis types
   - Integrates with Ollama LLM models

2. **Agent Orchestrator** (`metadevdroid.orchestrator.graph.AgentOrchestrator`)
   - LangGraph-based workflow orchestration
   - Supports sequential and parallel execution
   - Manages agent lifecycle and state

3. **Shared Memory** (`metadevdroid.shared_memory`)
   - **SQLite**: Structured report storage
   - **Chroma**: Vector embeddings for semantic search
   - **Redis**: Quick lookups and caching

4. **FastAPI Routes** (`metadevdroid.api.routes.market`)
   - RESTful API endpoints
   - Pydantic-validated requests/responses
   - Automatic OpenAPI documentation

## Configuration

### Agent Configuration

The Market Analyst Agent can be configured with the following parameters:

```python
from metadevdroid.agents.market import MarketAnalystAgent

agent = MarketAnalystAgent(
    agent_id="custom_agent_id",  # Optional: unique identifier
    name="MyMarketAgent",         # Optional: human-readable name
    config={
        "llm_model": "llama2",              # Ollama model to use
        "llm_base_url": "http://localhost:11434",  # Ollama API URL
    }
)
```

#### Configuration Options

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `agent_id` | str | Auto-generated UUID | Unique identifier for the agent |
| `name` | str | "MarketAnalystAgent" | Human-readable agent name |
| `llm_model` | str | "llama2" | Ollama model name |
| `llm_base_url` | str | "http://localhost:11434" | Ollama API endpoint |

### Orchestrator Configuration

```python
from metadevdroid.orchestrator.graph import AgentOrchestrator
from metadevdroid.shared_memory.memory_manager import SharedMemoryManager

memory_manager = SharedMemoryManager(
    sqlite_path="data/metadevdroid.db",
    chroma_path="data/chroma",
    redis_host="localhost",
    redis_port=6379,
)

orchestrator = AgentOrchestrator(memory_manager=memory_manager)
```

### Shared Memory Configuration

```python
from metadevdroid.shared_memory import SharedMemoryManager

memory = SharedMemoryManager(
    sqlite_path="path/to/database.db",  # SQLite database file
    chroma_path="path/to/chroma",        # Chroma persistence directory
    redis_host="localhost",              # Redis host
    redis_port=6379,                     # Redis port
)
```

## API Usage

### Starting the API Server

```bash
# Development mode with auto-reload
uvicorn metadevdroid.api.main:app --reload

# Production mode
uvicorn metadevdroid.api.main:app --host 0.0.0.0 --port 8000 --workers 4
```

### API Endpoints

#### 1. Analyze Market

**Endpoint:** `POST /agents/market/analyze`

Perform a comprehensive market analysis.

**Request Body:**

```json
{
  "target_domain": "AI SaaS",
  "competitors": ["OpenAI", "Anthropic", "Google AI"],
  "analysis_depth": "detailed",
  "include_trends": true,
  "include_competitors": true,
  "include_niches": true
}
```

**Parameters:**

- `target_domain` (required): Domain or industry to analyze
- `competitors` (optional): List of competitor names
- `analysis_depth` (optional): "quick" or "detailed" (default: "detailed")
- `include_trends` (optional): Include market trend analysis (default: true)
- `include_competitors` (optional): Include competitor analysis (default: true)
- `include_niches` (optional): Include niche discovery (default: true)

**Response:**

```json
{
  "status": "success",
  "analysis_id": "market_analysis_20231216_120000",
  "target_domain": "AI SaaS",
  "market_trends": {
    "summary": "The AI SaaS market is experiencing rapid growth...",
    "market_size": "Growing rapidly",
    "growth_rate": "15-20% annually",
    "key_trends": ["AI adoption", "Cloud migration"],
    "opportunities": ["AI-powered analytics"],
    "threats": ["Market saturation"],
    "depth": "detailed"
  },
  "competitor_analysis": {
    "summary": "Competitive landscape analysis...",
    "competitors": [
      {
        "name": "OpenAI",
        "market_position": "Strong",
        "strengths": ["Brand recognition", "Technology"],
        "weaknesses": ["Pricing", "Accessibility"],
        "value_proposition": "Leading AI platform"
      }
    ],
    "key_insights": ["Market is competitive"],
    "depth": "detailed"
  },
  "niche_opportunities": {
    "summary": "Identified niche opportunities...",
    "niches": [
      {
        "name": "SMB Market",
        "description": "Small businesses seeking affordable AI",
        "opportunity_score": 8.5,
        "rationale": "Underserved segment"
      }
    ],
    "depth": "detailed"
  },
  "timestamp": "2023-12-16T12:00:00",
  "metadata": {
    "agent_id": "agent-123",
    "agent_name": "MarketAnalystAgent",
    "analysis_depth": "detailed"
  },
  "shared_memory": {
    "sqlite_report_id": "market_analysis_20231216_120000",
    "chroma_insight_ids": [
      "market_analysis_20231216_120000_trends",
      "market_analysis_20231216_120000_competitors"
    ],
    "redis_cache_key": "analysis:market_analysis_20231216_120000"
  }
}
```

#### 2. Get Analysis

**Endpoint:** `GET /agents/market/analyze/{analysis_id}`

Retrieve a previous analysis by its ID.

**Response:** Same structure as the analyze endpoint.

#### 3. Search Insights

**Endpoint:** `GET /agents/market/search?query={query}&limit={limit}`

Search for similar insights using semantic search.

**Parameters:**
- `query`: Search query text
- `limit`: Maximum number of results (default: 5)

**Response:**

```json
{
  "query": "AI market trends",
  "results": [
    {
      "id": "insight_id_1",
      "text": "AI market growing rapidly...",
      "metadata": {
        "analysis_id": "...",
        "type": "market_trends",
        "domain": "AI SaaS"
      },
      "score": 0.95
    }
  ],
  "count": 1
}
```

#### 4. List Analyses

**Endpoint:** `GET /agents/market/list?target_domain={domain}&limit={limit}`

List available analyses with optional filtering.

**Parameters:**
- `target_domain` (optional): Filter by domain
- `limit` (optional): Maximum results (default: 100)

**Response:**

```json
{
  "analyses": [
    {
      "id": 1,
      "analysis_id": "market_analysis_20231216_120000",
      "agent_id": "agent-123",
      "agent_name": "MarketAnalystAgent",
      "target_domain": "AI SaaS",
      "report_type": "market_analysis",
      "created_at": "2023-12-16T12:00:00"
    }
  ],
  "count": 1,
  "filters": {
    "target_domain": "AI SaaS"
  }
}
```

## Orchestration Patterns

### Sequential Execution

Agents run one after another in a defined order:

```python
from metadevdroid.orchestrator.graph import AgentOrchestrator
from metadevdroid.agents.market import MarketAnalystAgent

orchestrator = AgentOrchestrator()

# Register agents
market_agent = MarketAnalystAgent()
orchestrator.register_agent(market_agent, "market_analyst")

# Build sequential workflow
orchestrator.build_sequential_workflow(["market_analyst"])

# Execute
inputs = {"target_domain": "AI SaaS"}
results = await orchestrator.execute_workflow(inputs, workflow_type="sequential")
```

### Parallel Execution

Multiple agents run concurrently:

```python
# Register multiple agents
agent1 = MarketAnalystAgent(name="Agent1")
agent2 = MarketAnalystAgent(name="Agent2")

orchestrator.register_agent(agent1, "agent_1")
orchestrator.register_agent(agent2, "agent_2")

# Build parallel workflow (both agents run simultaneously)
orchestrator.build_parallel_workflow([
    ["agent_1", "agent_2"]  # These run in parallel
])

results = await orchestrator.execute_workflow(inputs, workflow_type="parallel")
```

### Direct Agent Execution

Execute a single agent without workflow:

```python
results = await orchestrator.execute_agent("market_analyst", inputs)
```

## Extension Patterns

### Creating Custom Analysts

To create a new analyst agent, extend `BaseAgent`:

```python
from metadevdroid.agents.base import BaseAgent
from typing import Any, Dict

class CustomAnalystAgent(BaseAgent):
    """Custom analyst for specific domain."""
    
    async def validate_inputs(self, inputs: Dict[str, Any]) -> bool:
        """Validate input data."""
        # Add validation logic
        return "required_field" in inputs
    
    async def execute(self, inputs: Dict[str, Any]) -> Dict[str, Any]:
        """Execute analysis."""
        if not await self.validate_inputs(inputs):
            return {"status": "error", "error": "Invalid inputs"}
        
        # Perform analysis
        results = {
            "status": "success",
            "analysis_id": f"custom_analysis_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}",
            "data": {
                # Your analysis results
            }
        }
        
        return results
```

### Registering Custom Agents

```python
custom_agent = CustomAnalystAgent(name="CustomAgent")
orchestrator.register_agent(custom_agent, "custom_analyst")

# Use in workflows
orchestrator.build_sequential_workflow(["market_analyst", "custom_analyst"])
```

### Custom Prompts

Modify the Market Analyst Agent prompts:

```python
from metadevdroid.agents.market import MarketAnalystAgent

class CustomMarketAgent(MarketAnalystAgent):
    MARKET_TREND_PROMPT = """
    Custom prompt for market trends...
    Domain: {domain}
    """
    
    COMPETITOR_ANALYSIS_PROMPT = """
    Custom competitor analysis prompt...
    """
```

### Custom Storage Backends

Extend shared memory with custom storage:

```python
from metadevdroid.shared_memory.memory_manager import SharedMemoryManager

class CustomMemoryManager(SharedMemoryManager):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Add custom storage initialization
    
    def store_custom_data(self, data):
        # Implement custom storage logic
        pass
```

## Testing

### Running Tests

```bash
# Run all tests
pytest

# Run with coverage
pytest --cov=src/metadevdroid --cov-report=html

# Run specific test file
pytest tests/test_market_agent.py

# Run specific test
pytest tests/test_market_agent.py::test_agent_initialization
```

### Mocking LLM Responses

The agent automatically handles missing LLM connections for testing:

```python
# Agent will return mock data if LLM is unavailable
agent = MarketAnalystAgent()
results = await agent.execute({"target_domain": "Test"})
# Returns mock data for testing
```

### Custom Mocks

```python
from unittest.mock import Mock

agent = MarketAnalystAgent()
mock_llm = Mock()
mock_llm.invoke = Mock(return_value="Mocked response")
agent.llm = mock_llm

results = await agent.execute(inputs)
```

## Best Practices

### 1. Error Handling

Always check the status in responses:

```python
results = await agent.execute(inputs)
if results["status"] == "error":
    print(f"Error: {results.get('error')}")
```

### 2. Memory Management

Store important analyses for future reference:

```python
if results["status"] == "success":
    memory_manager.store_analysis(
        analysis_id=results["analysis_id"],
        agent_id=agent.agent_id,
        agent_name=agent.name,
        target_domain=results["target_domain"],
        analysis_data=results,
    )
```

### 3. Caching

Use Redis for frequently accessed analyses:

```python
# Check cache first
cached = memory_manager.redis.get_cached_analysis(analysis_id)
if cached:
    return cached

# Otherwise perform analysis
results = await agent.execute(inputs)
```

### 4. Concurrent Execution

Use parallel workflows for independent analyses:

```python
# Analyze multiple domains concurrently
orchestrator.build_parallel_workflow([
    ["agent_domain1", "agent_domain2", "agent_domain3"]
])
```

### 5. Configuration Management

Use environment variables for configuration:

```python
import os

config = {
    "llm_model": os.getenv("OLLAMA_MODEL", "llama2"),
    "llm_base_url": os.getenv("OLLAMA_BASE_URL", "http://localhost:11434"),
}

agent = MarketAnalystAgent(config=config)
```

## Troubleshooting

### LLM Connection Issues

If Ollama is not available, the agent will use mock data:

```python
# Check if LLM is connected
if agent.llm is None:
    print("LLM not available, using mock mode")
    error = agent.get_state("llm_error")
    print(f"Error: {error}")
```

### Memory Storage Issues

Check individual storage backends:

```python
# Test SQLite
success = memory_manager.sqlite.store_report(...)
if not success:
    print("SQLite storage failed")

# Test Redis
if not memory_manager.redis.client:
    print("Redis not available, using mock mode")
```

### Performance Optimization

1. **Use quick analysis** for faster results:
   ```python
   inputs = {"target_domain": "AI", "analysis_depth": "quick"}
   ```

2. **Disable unnecessary analyses**:
   ```python
   inputs = {
       "target_domain": "AI",
       "include_trends": True,
       "include_competitors": False,  # Skip if not needed
       "include_niches": False,
   }
   ```

3. **Cache frequently accessed data** in Redis

4. **Use parallel execution** for multiple domains

## API Examples

### cURL Examples

```bash
# Analyze market
curl -X POST "http://localhost:8000/agents/market/analyze" \
  -H "Content-Type: application/json" \
  -d '{
    "target_domain": "AI SaaS",
    "competitors": ["OpenAI", "Anthropic"],
    "analysis_depth": "detailed"
  }'

# Get analysis
curl "http://localhost:8000/agents/market/analyze/market_analysis_20231216_120000"

# Search insights
curl "http://localhost:8000/agents/market/search?query=AI%20trends&limit=5"

# List analyses
curl "http://localhost:8000/agents/market/list?target_domain=AI%20SaaS&limit=10"
```

### Python Examples

```python
import httpx

# Analyze market
async with httpx.AsyncClient() as client:
    response = await client.post(
        "http://localhost:8000/agents/market/analyze",
        json={
            "target_domain": "AI SaaS",
            "competitors": ["OpenAI", "Anthropic"],
        }
    )
    data = response.json()
    print(f"Analysis ID: {data['analysis_id']}")
```

### JavaScript/TypeScript Examples

```javascript
// Analyze market
const response = await fetch('http://localhost:8000/agents/market/analyze', {
  method: 'POST',
  headers: { 'Content-Type': 'application/json' },
  body: JSON.stringify({
    target_domain: 'AI SaaS',
    competitors: ['OpenAI', 'Anthropic'],
    analysis_depth: 'detailed'
  })
});

const data = await response.json();
console.log('Analysis ID:', data.analysis_id);
```

## Future Enhancements

Potential areas for extension:

1. **Additional Analysts**
   - Financial analyst
   - Social media analyst
   - Customer sentiment analyst

2. **Enhanced LLM Integration**
   - Support for multiple LLM providers
   - Model selection per analysis type
   - Streaming responses

3. **Advanced Workflows**
   - Conditional routing based on results
   - Feedback loops for iterative refinement
   - Multi-stage analysis pipelines

4. **Visualization**
   - Dashboard for analysis results
   - Trend visualization
   - Competitive positioning maps

5. **Notifications**
   - Webhook support for analysis completion
   - Email/Slack notifications
   - Scheduled analyses

## Contributing

To contribute new analysts or features:

1. Extend `BaseAgent` for new agent types
2. Add corresponding Pydantic models
3. Create API routes
4. Write comprehensive tests
5. Update documentation

## License

MIT License - see LICENSE file for details
