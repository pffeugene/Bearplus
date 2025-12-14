from abc import ABC, abstractmethod
from typing import Any, Dict, Optional
from opentelemetry import trace


tracer = trace.get_tracer(__name__)


class BaseAgent(ABC):
    def __init__(self, name: str, shared_memory: Optional[Any] = None):
        self.name = name
        self.shared_memory = shared_memory
    
    @abstractmethod
    async def execute(self, input_data: Dict[str, Any]) -> Dict[str, Any]:
        pass
    
    @abstractmethod
    def validate_input(self, input_data: Dict[str, Any]) -> bool:
        pass
    
    @abstractmethod
    def validate_output(self, output_data: Dict[str, Any]) -> bool:
        pass
    
    @abstractmethod
    async def get_fallback_output(self, input_data: Dict[str, Any]) -> Dict[str, Any]:
        pass
    
    async def run_with_tracing(self, input_data: Dict[str, Any]) -> Dict[str, Any]:
        with tracer.start_as_current_span(f"{self.name}.execute") as span:
            span.set_attribute("agent.name", self.name)
            span.set_attribute("agent.input_keys", ",".join(input_data.keys()))
            
            try:
                result = await self.execute(input_data)
                span.set_attribute("agent.status", "success")
                return result
            except Exception as e:
                span.set_attribute("agent.status", "error")
                span.set_attribute("agent.error", str(e))
                raise
