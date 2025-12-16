"""QA Agent wrapper for orchestrator integration."""

import asyncio
import logging
from typing import Dict, Any

from ..agents.qa import QAEngineerAgent, QAConfiguration


logger = logging.getLogger(__name__)


class QAAgentWrapper:
    """Wrapper for QA Engineer Agent to integrate with orchestrator."""
    
    def __init__(self, shared_memory):
        """Initialize QA agent wrapper.
        
        Args:
            shared_memory: Shared memory system
        """
        self.shared_memory = shared_memory
        self.qa_agent = QAEngineerAgent(shared_memory)
        self.logger = logging.getLogger(__name__)
    
    async def execute_qa_pipeline(self, qa_config: QAConfiguration) -> Dict[str, Any]:
        """Execute the QA pipeline with the given configuration.
        
        Args:
            qa_config: QA configuration
            
        Returns:
            QA pipeline execution results
        """
        try:
            # Delegate to the main QA agent
            results = await self.qa_agent.execute_qa_pipeline(qa_config)
            
            logger.info("QA pipeline executed successfully via wrapper")
            return results
            
        except Exception as e:
            logger.error(f"Error executing QA pipeline via wrapper: {e}")
            raise