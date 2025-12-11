"""Orchestrator pipeline for coordinating multi-agent workflows."""

import logging
from typing import Any, Dict, List, Optional

from ..agents.base import Agent
from ..agents.product_owner_agent import ProductOwnerAgent
from ..memory.shared_memory import SharedMemory
from ..models.schemas import AgentRunStatus

logger = logging.getLogger(__name__)


class OrchestratorPipeline:
    """Orchestrates the execution of multiple agents in sequence.

    The pipeline manages:
    - Agent workflow coordination
    - Data flow between stages
    - Telemetry and logging
    - Error handling and recovery
    """

    def __init__(self, memory: SharedMemory):
        """Initialize the orchestrator pipeline.

        Args:
            memory: Shared memory instance for persisting state
        """
        self.memory = memory
        self.stages: List[Agent] = []
        logger.info("Initialized OrchestratorPipeline")

    def add_stage(self, agent: Agent):
        """Add an agent as a pipeline stage.

        Args:
            agent: Agent instance to add
        """
        self.stages.append(agent)
        logger.info(f"Added stage: {agent.name}")

    def register_product_owner_stage(
        self, agent: Optional[ProductOwnerAgent] = None, llm: Optional[Any] = None
    ) -> ProductOwnerAgent:
        """Register Product Owner agent as the first stage.

        Args:
            agent: ProductOwnerAgent instance (creates new if None)
            llm: Language model to use if creating new agent

        Returns:
            The registered ProductOwnerAgent
        """
        if agent is None:
            agent = ProductOwnerAgent(memory=self.memory, llm=llm)

        self.add_stage(agent)
        return agent

    async def run_product_owner_stage(
        self, project_brief: str, additional_context: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """Run just the Product Owner stage.

        Args:
            project_brief: Project brief description
            additional_context: Additional context data

        Returns:
            Output from Product Owner agent
        """
        run_id = self.memory.create_run(
            agent_type="product_owner", metadata=additional_context or {}
        )

        logger.info(f"Starting Product Owner stage for run {run_id}")
        self.log_pipeline_event("stage_start", {"stage": "product_owner", "run_id": run_id})

        try:
            product_owner_agent = None
            for agent in self.stages:
                if isinstance(agent, ProductOwnerAgent):
                    product_owner_agent = agent
                    break

            if product_owner_agent is None:
                product_owner_agent = self.register_product_owner_stage()

            input_data = {
                "project_brief": project_brief,
                "run_id": run_id,
                **(additional_context or {}),
            }

            output = await product_owner_agent.run(input_data)

            self.log_pipeline_event(
                "stage_complete",
                {"stage": "product_owner", "run_id": run_id, "status": "success"},
            )

            return output

        except Exception as e:
            logger.error(f"Product Owner stage failed for run {run_id}: {str(e)}")
            self.log_pipeline_event(
                "stage_error",
                {"stage": "product_owner", "run_id": run_id, "error": str(e)},
            )
            raise

    async def run_full_pipeline(
        self, project_brief: str, additional_context: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """Run the complete multi-stage pipeline.

        Args:
            project_brief: Project brief description
            additional_context: Additional context data

        Returns:
            Final output from all pipeline stages
        """
        logger.info("Starting full pipeline execution")
        self.log_pipeline_event("pipeline_start", {"stages": len(self.stages)})

        try:
            context = {"project_brief": project_brief, **(additional_context or {})}

            for idx, agent in enumerate(self.stages):
                logger.info(f"Executing stage {idx + 1}/{len(self.stages)}: {agent.name}")
                self.log_pipeline_event(
                    "stage_start", {"stage_index": idx, "stage_name": agent.name}
                )

                output = await agent.run(context)

                context.update(output)

                self.log_pipeline_event(
                    "stage_complete", {"stage_index": idx, "stage_name": agent.name}
                )

            self.log_pipeline_event("pipeline_complete", {"stages_executed": len(self.stages)})
            return context

        except Exception as e:
            logger.error(f"Pipeline execution failed: {str(e)}")
            self.log_pipeline_event("pipeline_error", {"error": str(e)})
            raise

    def log_pipeline_event(self, event: str, data: Dict[str, Any]):
        """Log pipeline telemetry event.

        Args:
            event: Event name
            data: Event data
        """
        logger.info(f"[PIPELINE] TELEMETRY - {event}: {data}")

    def get_stage_count(self) -> int:
        """Get the number of stages in the pipeline.

        Returns:
            Number of stages
        """
        return len(self.stages)

    def get_stage_names(self) -> List[str]:
        """Get names of all pipeline stages.

        Returns:
            List of stage names
        """
        return [agent.name for agent in self.stages]
