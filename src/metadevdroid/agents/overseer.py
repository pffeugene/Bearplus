"""Overseer Agent for evaluating and improving agent outputs."""

import asyncio
import json
import logging
import time
from typing import Any, Dict, List, Optional, Union
from uuid import UUID, uuid4

from langchain.schema import BaseMessage, HumanMessage, SystemMessage

from metadevdroid.agents.observability import get_metrics_collector, get_structured_logger
from metadevdroid.memory import (
    CorrectiveAction,
    EvaluationReport,
    EvaluationResult,
    EvaluationRubric,
    RunMetadata,
    SharedMemoryStore,
    SOPUpdate,
    get_shared_memory,
    get_default_code_agent_rubric,
    get_default_analysis_agent_rubric,
    get_default_planning_agent_rubric,
)

logger = logging.getLogger(__name__)


class EvaluationContext:
    """Context for evaluation operations."""

    def __init__(
        self,
        task_id: str,
        agent_type: str,
        artifacts: Dict[str, Any],
        metadata: Optional[Dict[str, Any]] = None,
    ):
        self.task_id = task_id
        self.agent_type = agent_type
        self.artifacts = artifacts
        self.metadata = metadata or {}
        self.start_time = time.time()


class OverseerAgent:
    """Agent responsible for evaluating outputs and providing improvement recommendations."""

    def __init__(
        self,
        llm: Any,  # Using Any for now to avoid import issues
        shared_memory: Optional[SharedMemoryStore] = None,
        auto_apply_sop_updates: bool = False,
    ):
        """Initialize the Overseer Agent.
        
        Args:
            llm: Language model for evaluation
            shared_memory: Shared memory store instance
            auto_apply_sop_updates: Whether to automatically apply SOP updates
        """
        self.llm = llm
        self.shared_memory = shared_memory or get_shared_memory()
        self.auto_apply_sop_updates = auto_apply_sop_updates
        
        # Initialize observability
        self.metrics = get_metrics_collector()
        self.structured_log = get_structured_logger()

    async def evaluate_agent_run(
        self,
        context: EvaluationContext,
        rubric: Optional[EvaluationRubric] = None,
    ) -> EvaluationReport:
        """Evaluate an agent run and generate a comprehensive report.
        
        Args:
            context: Evaluation context with artifacts and metadata
            rubric: Evaluation rubric to use (uses default if None)
            
        Returns:
            EvaluationReport with scores and recommendations
        """
        self.metrics.record_evaluation_start(context.task_id, context.agent_type)
        self.structured_log.log_evaluation_start(
            context.task_id, 
            context.agent_type, 
            len(context.artifacts),
            rubric.name if rubric else "default"
        )
        
        logger.info(f"Starting evaluation for task {context.task_id}, agent type {context.agent_type}")
        
        # Get or create evaluation rubric
        if rubric is None:
            rubric = self._get_default_rubric(context.agent_type)
        
        try:
            # Evaluate each dimension
            dimension_scores = []
            for i, dimension in enumerate(rubric.dimensions):
                progress = (i + 1) / len(rubric.dimensions)
                self.structured_log.log_evaluation_progress(
                    context.task_id, dimension.name, progress
                )
                
                score = await self._evaluate_dimension(
                    dimension, context.artifacts, context.metadata
                )
                dimension_scores.append(score)
                
                self.structured_log.log_dimension_score(
                    context.task_id, dimension.name, score.score, score.reasoning
                )
            
            # Calculate overall score
            overall_score = self._calculate_overall_score(rubric, dimension_scores)
            
            # Generate corrective actions
            corrective_actions = await self._generate_corrective_actions(
                context, rubric, dimension_scores, overall_score
            )
            
            self.structured_log.log_corrective_actions(
                context.task_id, corrective_actions, overall_score
            )
            
            # Create evaluation report
            report = EvaluationReport(
                id=uuid4(),
                task_id=context.task_id,
                agent_type=context.agent_type,
                rubric_id=rubric.id,
                overall_score=overall_score,
                dimension_scores=dimension_scores,
                corrective_actions=corrective_actions,
                artifacts_evaluated=list(context.artifacts.keys()),
                evaluation_metadata={
                    "evaluation_time_seconds": time.time() - context.start_time,
                    "rubric_version": rubric.version,
                    "rubric_name": rubric.name,
                    **context.metadata,
                },
                completed_at=time.time(),
            )
            
            # Save to shared memory
            await self._save_evaluation_report(report)
            
            # Record metrics for successful completion
            self.metrics.record_evaluation_complete(
                report, time.time() - context.start_time
            )
            
            # Apply SOP updates if enabled
            if self.auto_apply_sop_updates:
                await self._apply_sop_updates(report)
            
            logger.info(f"Completed evaluation for task {context.task_id}, score: {overall_score:.3f}")
            return report
            
        except Exception as e:
            self.metrics.record_evaluation_error(context.task_id, e)
            logger.error(f"Evaluation failed for task {context.task_id}: {e}")
            raise

    async def _evaluate_dimension(
        self,
        dimension: EvaluationDimension,
        artifacts: Dict[str, Any],
        metadata: Dict[str, Any],
    ) -> EvaluationResult:
        """Evaluate a single dimension using LLM analysis."""
        
        # Prepare evaluation prompt
        prompt = self._build_evaluation_prompt(dimension, artifacts, metadata)
        
        try:
            # Get LLM evaluation
            response = await self._call_llm(prompt)
            
            # Parse the response to extract score and reasoning
            score, reasoning = self._parse_llm_response(response, dimension)
            
            # Extract evidence from artifacts
            evidence = self._extract_evidence(dimension, artifacts)
            
            return EvaluationResult(
                dimension_name=dimension.name,
                score=score,
                reasoning=reasoning,
                evidence=evidence,
            )
            
        except Exception as e:
            logger.error(f"Error evaluating dimension {dimension.name}: {e}")
            # Return a neutral score with error reasoning
            return EvaluationResult(
                dimension_name=dimension.name,
                score=0.5,
                reasoning=f"Evaluation failed: {str(e)}",
                evidence=[],
            )

    def _build_evaluation_prompt(
        self,
        dimension: EvaluationDimension,
        artifacts: Dict[str, Any],
        metadata: Dict[str, Any],
    ) -> str:
        """Build a prompt for LLM-based evaluation."""
        
        artifacts_str = json.dumps(artifacts, indent=2, default=str)
        metadata_str = json.dumps(metadata, indent=2, default=str)
        
        prompt = f"""
You are an expert evaluator. Please analyze the following agent output against the specified dimension:

**DIMENSION: {dimension.name}**
**DESCRIPTION: {dimension.description}**
**WEIGHT: {dimension.weight}**

**SCORING RUBRIC:**
{json.dumps(dimension.scoring_rubric, indent=2)}

**THRESHOLDS:**
{json.dumps(dimension.thresholds, indent=2)}

**ARTIFACTS TO EVALUATE:**
```json
{artifacts_str}
```

**METADATA:**
```json
{metadata_str}
```

**TASK:** Provide a detailed evaluation of the artifacts against the dimension. Consider:
1. Quality of the output relative to the dimension criteria
2. How well the output meets the described requirements
3. Specific strengths and weaknesses

**OUTPUT FORMAT:** Return your response as JSON with the following structure:
{{
    "score": <number between 0.0 and 1.0>,
    "reasoning": "<detailed explanation of the score>",
    "confidence": <number between 0.0 and 1.0>
}}

Be honest and objective in your evaluation.
"""
        return prompt

    async def _call_llm(self, prompt: str) -> str:
        """Call the LLM with the given prompt."""
        messages = [
            SystemMessage(content="You are a professional code and system evaluator."),
            HumanMessage(content=prompt),
        ]
        
        # Use asyncio to run LLM call in thread pool
        loop = asyncio.get_event_loop()
        response = await loop.run_in_executor(
            None, lambda: self.llm.invoke(messages)
        )
        return response

    def _parse_llm_response(
        self, response: str, dimension: EvaluationDimension
    ) -> tuple[float, str]:
        """Parse LLM response to extract score and reasoning."""
        try:
            # Try to parse as JSON
            response_json = json.loads(response)
            score = float(response_json.get("score", 0.5))
            reasoning = response_json.get("reasoning", "No reasoning provided")
            
            # Validate score range
            score = max(0.0, min(1.0, score))
            
            return score, reasoning
            
        except (json.JSONDecodeError, ValueError, KeyError) as e:
            logger.warning(f"Could not parse LLM response as JSON: {e}")
            
            # Fallback: extract score from text using pattern matching
            score = self._extract_score_from_text(response, dimension.scoring_rubric)
            reasoning = f"Extracted from text response: {response[:200]}..."
            
            return score, reasoning

    def _extract_score_from_text(self, response: str, rubric: Dict[str, float]) -> float:
        """Extract score from text response using rubric keywords."""
        response_lower = response.lower()
        
        # Look for explicit numeric scores
        import re
        numbers = re.findall(r'(\d+\.?\d*)', response)
        if numbers:
            # If we find a percentage, convert to decimal
            if any('%' in response or 'percent' in word for word in response.split()):
                try:
                    return float(numbers[0]) / 100.0
                except ValueError:
                    pass
            
            # If we find a decimal between 0 and 1
            try:
                score = float(numbers[0])
                if 0.0 <= score <= 1.0:
                    return score
                elif score <= 10:  # Assume it's out of 10
                    return score / 10.0
            except ValueError:
                pass
        
        # Look for qualitative scores
        score_mapping = {
            'excellent': 1.0,
            'very good': 0.9,
            'good': 0.8,
            'decent': 0.7,
            'acceptable': 0.6,
            'fair': 0.5,
            'poor': 0.4,
            'bad': 0.3,
            'very poor': 0.2,
            'terrible': 0.1,
            'unacceptable': 0.0,
        }
        
        for term, score in score_mapping.items():
            if term in response_lower:
                return score
        
        # Fallback to 0.5
        return 0.5

    def _extract_evidence(self, dimension: EvaluationDimension, artifacts: Dict[str, Any]) -> List[str]:
        """Extract evidence from artifacts relevant to the dimension."""
        evidence = []
        
        for artifact_name, artifact_data in artifacts.items():
            # This is a simplified evidence extraction
            # In a real implementation, this would be more sophisticated
            if isinstance(artifact_data, str):
                evidence.append(f"Text artifact '{artifact_name}': {artifact_data[:100]}...")
            elif isinstance(artifact_data, dict):
                evidence.append(f"Structured artifact '{artifact_name}': {json.dumps(artifact_data, default=str)}")
            else:
                evidence.append(f"Artifact '{artifact_name}': {str(artifact_data)}")
        
        return evidence

    def _calculate_overall_score(
        self, rubric: EvaluationRubric, dimension_scores: List[EvaluationResult]
    ) -> float:
        """Calculate weighted overall score from dimension scores."""
        total_weight = sum(d.weight for d in rubric.dimensions)
        if total_weight == 0:
            return 0.0
        
        weighted_sum = 0.0
        for result in dimension_scores:
            dimension = next((d for d in rubric.dimensions if d.name == result.dimension_name), None)
            if dimension:
                weighted_sum += result.score * dimension.weight
        
        return weighted_sum / total_weight

    async def _generate_corrective_actions(
        self,
        context: EvaluationContext,
        rubric: EvaluationRubric,
        dimension_scores: List[EvaluationResult],
        overall_score: float,
    ) -> List[CorrectiveAction]:
        """Generate corrective actions based on evaluation results."""
        actions = []
        
        # Check for low-scoring dimensions
        for result in dimension_scores:
            dimension = next((d for d in rubric.dimensions if d.name == result.dimension_name), None)
            if dimension and result.score < dimension.thresholds.get("warning", 0.7):
                
                if result.score < dimension.thresholds.get("critical", 0.5):
                    priority = "high"
                else:
                    priority = "medium"
                
                action = CorrectiveAction(
                    action_type="agent_retraining",
                    description=f"Agent needs improvement in {result.dimension_name} (score: {result.score:.2f})",
                    priority=priority,
                    parameters={
                        "dimension": result.dimension_name,
                        "current_score": result.score,
                        "reasoning": result.reasoning,
                        "target_score": 0.8,
                    },
                )
                actions.append(action)
        
        # Check overall score
        if overall_score < 0.6:
            action = CorrectiveAction(
                action_type="update_sop",
                description="Overall agent performance below acceptable threshold",
                priority="high",
                parameters={
                    "overall_score": overall_score,
                    "target_score": 0.8,
                    "low_scoring_dimensions": [r.dimension_name for r in dimension_scores if r.score < 0.6],
                },
            )
            actions.append(action)
        
        # SOP-specific recommendations
        sop_updates = await self._generate_sop_updates(context, rubric, dimension_scores)
        actions.extend(sop_updates)
        
        return actions

    async def _generate_sop_updates(
        self,
        context: EvaluationContext,
        rubric: EvaluationRubric,
        dimension_scores: List[EvaluationResult],
    ) -> List[CorrectiveAction]:
        """Generate SOP update recommendations."""
        actions = []
        
        # Check for common patterns that suggest SOP improvements
        for result in dimension_scores:
            if "quality" in result.dimension_name.lower() and result.score < 0.7:
                action = CorrectiveAction(
                    action_type="update_sop",
                    description=f"Update SOP to improve {result.dimension_name}",
                    priority="medium",
                    parameters={
                        "sop_name": f"{context.agent_type}_guidelines",
                        "update_type": "quality_improvement",
                        "dimension": result.dimension_name,
                        "reasoning": result.reasoning,
                    },
                )
                actions.append(action)
        
        return actions

    async def _apply_sop_updates(self, report: EvaluationReport) -> None:
        """Apply SOP updates automatically if enabled."""
        for action in report.corrective_actions:
            if action.action_type == "update_sop" and action.parameters:
                sop_name = action.parameters.get("sop_name")
                if sop_name:
                    sop_update = SOPUpdate(
                        sop_name=sop_name,
                        update_type="auto_generated",
                        content=f"Update based on evaluation report {report.id}",
                        rationale=action.description,
                        evaluation_report_id=report.id,
                    )
                    
                    self.shared_memory.save_sop_update(sop_update)
                    self.structured_log.log_sop_update(
                        sop_name, "auto_generated", report.id
                    )
                    logger.info(f"Applied SOP update for {sop_name}")

    def _get_default_rubric(self, agent_type: str) -> EvaluationRubric:
        """Get appropriate default rubric for agent type."""
        if "code" in agent_type.lower():
            return get_default_code_agent_rubric()
        elif "analysis" in agent_type.lower() or "research" in agent_type.lower():
            return get_default_analysis_agent_rubric()
        elif "planning" in agent_type.lower() or "strategy" in agent_type.lower():
            return get_default_planning_agent_rubric()
        else:
            # Return a generic rubric
            return get_default_code_agent_rubric()

    async def _save_evaluation_report(self, report: EvaluationReport) -> None:
        """Save evaluation report to shared memory."""
        try:
            self.shared_memory.save_evaluation_report(report)
        except Exception as e:
            logger.error(f"Failed to save evaluation report: {e}")

    # Manual evaluation endpoints
    async def evaluate_by_task_id(self, task_id: str) -> Optional[EvaluationReport]:
        """Manually evaluate a completed task by task ID."""
        
        # Get run metadata
        run_metadata = self.shared_memory.get_run_metadata(task_id)
        if not run_metadata:
            logger.warning(f"No run metadata found for task {task_id}")
            return None
        
        # Retrieve artifacts
        artifacts = {}
        for artifact_id in run_metadata.artifacts:
            artifact = self.shared_memory.get_artifact(artifact_id)
            if artifact:
                artifacts[artifact_id] = artifact
        
        # Create evaluation context
        context = EvaluationContext(
            task_id=task_id,
            agent_type=run_metadata.agent_type,
            artifacts=artifacts,
            metadata={
                "input_parameters": run_metadata.input_parameters,
                "output_summary": run_metadata.output_summary,
            },
        )
        
        return await self.evaluate_agent_run(context)

    async def batch_evaluate(self, task_ids: List[str]) -> List[EvaluationReport]:
        """Evaluate multiple tasks in batch."""
        reports = []
        
        for task_id in task_ids:
            try:
                report = await self.evaluate_by_task_id(task_id)
                if report:
                    reports.append(report)
            except Exception as e:
                logger.error(f"Failed to evaluate task {task_id}: {e}")
        
        return reports

    def get_evaluation_summary(self, agent_type: Optional[str] = None) -> Dict[str, Any]:
        """Get evaluation summary statistics."""
        return self.shared_memory.get_evaluation_metrics(agent_type)