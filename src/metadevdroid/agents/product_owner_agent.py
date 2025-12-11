"""Product Owner Agent implementation."""

import json
import logging
from typing import Any, Dict, List, Optional

from langchain_core.language_models import BaseChatModel

from ..memory.shared_memory import SharedMemory
from ..models.schemas import (
    AgentRunStatus,
    Persona,
    PRDArtifact,
    Requirement,
    SuccessMetric,
)
from .base import Agent

logger = logging.getLogger(__name__)


class ProductOwnerAgent(Agent):
    """Product Owner Agent that generates PRDs from project briefs.

    This agent performs:
    1. Market context gathering (LLM queries + optional web search)
    2. PRD generation (requirements, personas, success metrics)
    3. Target audience definition
    4. Artifact persistence via SharedMemory
    """

    def __init__(
        self,
        llm: Optional[BaseChatModel] = None,
        memory: Optional[SharedMemory] = None,
        enable_web_search: bool = False,
    ):
        """Initialize Product Owner Agent.

        Args:
            llm: Language model to use
            memory: Shared memory instance
            enable_web_search: Whether to enable web search (stub for now)
        """
        super().__init__(name="ProductOwnerAgent", llm=llm, memory=memory)
        self.enable_web_search = enable_web_search

    async def run(self, input_data: Dict[str, Any]) -> Dict[str, Any]:
        """Execute the Product Owner agent workflow.

        Args:
            input_data: Must contain 'project_brief' key

        Returns:
            Dictionary with 'prd_artifact' and 'run_id'
        """
        self.emit_start_event(input_data)
        project_brief = input_data.get("project_brief", "")

        if not project_brief:
            raise ValueError("project_brief is required")

        try:
            run_id = input_data.get("run_id")
            if run_id and self.memory:
                self.memory.update_run_status(run_id, AgentRunStatus.RUNNING)

            market_context = await self._gather_market_context(project_brief)

            prd_artifact = await self._generate_prd(project_brief, market_context)

            if run_id and self.memory:
                self.memory.store_prd_artifact(run_id, prd_artifact)
                self.memory.update_run_status(run_id, AgentRunStatus.COMPLETED)

            output = {"prd_artifact": prd_artifact, "run_id": run_id}
            self.emit_complete_event(output)

            return output

        except Exception as e:
            self.emit_error_event(e)
            if run_id and self.memory:
                self.memory.update_run_status(run_id, AgentRunStatus.FAILED, str(e))
            raise

    async def _gather_market_context(self, project_brief: str) -> str:
        """Gather market context for the project.

        Args:
            project_brief: Brief description of the project

        Returns:
            Market context analysis
        """
        self.log_telemetry("market_context_start", {"brief_length": len(project_brief)})

        prompt = f"""You are a product manager analyzing a new project idea. 
Provide market context analysis for the following project:

Project Brief: {project_brief}

Analyze:
1. Target market size and characteristics
2. Current market trends relevant to this project
3. Potential competitive landscape
4. Key market opportunities and challenges

Provide a comprehensive market context analysis:"""

        market_context = self.invoke_llm(prompt)

        if self.enable_web_search:
            web_context = self._perform_web_search(project_brief)
            market_context = f"{market_context}\n\nWeb Research Findings:\n{web_context}"

        self.log_telemetry("market_context_complete", {"context_length": len(market_context)})
        return market_context

    def _perform_web_search(self, query: str) -> str:
        """Perform web search (stub implementation).

        Args:
            query: Search query

        Returns:
            Search results summary
        """
        logger.info(f"Web search stub called with query: {query[:50]}...")
        return "Web search functionality not yet implemented. Future integration planned."

    async def _generate_prd(self, project_brief: str, market_context: str) -> PRDArtifact:
        """Generate complete PRD artifact.

        Args:
            project_brief: Project brief
            market_context: Market context analysis

        Returns:
            PRDArtifact with all components
        """
        self.log_telemetry("prd_generation_start", {})

        project_name = await self._extract_project_name(project_brief)

        executive_summary = await self._generate_executive_summary(
            project_brief, market_context
        )

        target_audience = await self._define_target_audience(project_brief, market_context)

        personas = await self._generate_personas(project_brief, target_audience)

        requirements = await self._generate_requirements(project_brief, personas)

        success_metrics = await self._generate_success_metrics(project_brief, requirements)

        technical_constraints = await self._identify_technical_constraints(project_brief)

        competitive_analysis = await self._analyze_competition(project_brief, market_context)

        prd = PRDArtifact(
            project_name=project_name,
            executive_summary=executive_summary,
            target_audience=target_audience,
            market_context=market_context,
            personas=personas,
            requirements=requirements,
            success_metrics=success_metrics,
            technical_constraints=technical_constraints,
            competitive_analysis=competitive_analysis,
        )

        self.log_telemetry("prd_generation_complete", {"requirements": len(requirements)})
        return prd

    async def _extract_project_name(self, project_brief: str) -> str:
        """Extract or generate a project name."""
        prompt = f"""Based on this project brief, suggest a concise project name (2-4 words):

{project_brief}

Project name:"""

        response = self.invoke_llm(prompt)
        return response.strip().strip('"').strip("'")

    async def _generate_executive_summary(
        self, project_brief: str, market_context: str
    ) -> str:
        """Generate executive summary."""
        prompt = f"""Create a compelling executive summary for this project.

Project Brief: {project_brief}

Market Context: {market_context}

Write a 2-3 paragraph executive summary that captures the project vision, value proposition, and strategic importance:"""

        return self.invoke_llm(prompt)

    async def _define_target_audience(self, project_brief: str, market_context: str) -> str:
        """Define target audience."""
        prompt = f"""Define the target audience for this project.

Project Brief: {project_brief}

Market Context: {market_context}

Describe the target audience in detail, including demographics, psychographics, and behavioral characteristics:"""

        return self.invoke_llm(prompt)

    async def _generate_personas(self, project_brief: str, target_audience: str) -> List[Persona]:
        """Generate user personas."""
        prompt = f"""Create 2-3 detailed user personas for this project.

Project Brief: {project_brief}

Target Audience: {target_audience}

For each persona, provide:
- Name
- Description
- Goals (list)
- Pain points (list)
- Characteristics (key-value pairs)

Return ONLY a valid JSON array with this structure:
[
  {{
    "name": "Persona Name",
    "description": "Detailed description",
    "goals": ["goal1", "goal2"],
    "pain_points": ["pain1", "pain2"],
    "characteristics": {{"age_range": "25-35", "tech_savvy": "high"}}
  }}
]

JSON:"""

        response = self.invoke_llm(prompt)
        try:
            personas_data = json.loads(response.strip())
            return [Persona(**p) for p in personas_data]
        except json.JSONDecodeError:
            logger.warning("Failed to parse personas JSON, returning default")
            return [
                Persona(
                    name="Primary User",
                    description="Main user of the application",
                    goals=["Achieve efficiency", "Solve core problem"],
                    pain_points=["Current solutions inadequate", "Time consuming"],
                    characteristics={"type": "primary"},
                )
            ]

    async def _generate_requirements(
        self, project_brief: str, personas: List[Persona]
    ) -> List[Requirement]:
        """Generate product requirements."""
        personas_text = "\n".join([f"- {p.name}: {p.description}" for p in personas])

        prompt = f"""Generate 5-8 product requirements for this project.

Project Brief: {project_brief}

User Personas:
{personas_text}

For each requirement, provide:
- id (e.g., REQ-001)
- title
- description
- priority (high/medium/low)
- category (functional/non-functional/technical)

Return ONLY a valid JSON array:
[
  {{
    "id": "REQ-001",
    "title": "Requirement title",
    "description": "Detailed description",
    "priority": "high",
    "category": "functional"
  }}
]

JSON:"""

        response = self.invoke_llm(prompt)
        try:
            requirements_data = json.loads(response.strip())
            return [Requirement(**r) for r in requirements_data]
        except json.JSONDecodeError:
            logger.warning("Failed to parse requirements JSON, returning defaults")
            return [
                Requirement(
                    id="REQ-001",
                    title="Core Functionality",
                    description="Implement core features described in project brief",
                    priority="high",
                    category="functional",
                )
            ]

    async def _generate_success_metrics(
        self, project_brief: str, requirements: List[Requirement]
    ) -> List[SuccessMetric]:
        """Generate success metrics."""
        requirements_text = "\n".join([f"- {r.title}" for r in requirements[:5]])

        prompt = f"""Define 3-5 success metrics for this project.

Project Brief: {project_brief}

Key Requirements:
{requirements_text}

For each metric, provide:
- name
- description
- target
- measurement_method

Return ONLY a valid JSON array:
[
  {{
    "name": "Metric name",
    "description": "What this measures",
    "target": "Specific target",
    "measurement_method": "How to measure"
  }}
]

JSON:"""

        response = self.invoke_llm(prompt)
        try:
            metrics_data = json.loads(response.strip())
            return [SuccessMetric(**m) for m in metrics_data]
        except json.JSONDecodeError:
            logger.warning("Failed to parse metrics JSON, returning defaults")
            return [
                SuccessMetric(
                    name="User Adoption",
                    description="Number of active users",
                    target="1000 users in first quarter",
                    measurement_method="Track monthly active users",
                )
            ]

    async def _identify_technical_constraints(self, project_brief: str) -> str:
        """Identify technical constraints."""
        prompt = f"""Identify potential technical constraints and considerations for this project.

Project Brief: {project_brief}

List technical constraints including:
- Platform/technology requirements
- Performance considerations
- Security requirements
- Scalability needs
- Integration requirements

Technical constraints:"""

        return self.invoke_llm(prompt)

    async def _analyze_competition(self, project_brief: str, market_context: str) -> str:
        """Analyze competitive landscape."""
        prompt = f"""Analyze the competitive landscape for this project.

Project Brief: {project_brief}

Market Context: {market_context}

Provide:
- Direct competitors
- Indirect competitors
- Competitive advantages
- Market differentiation opportunities

Competitive analysis:"""

        return self.invoke_llm(prompt)
