"""Default evaluation rubrics for different agent types."""

from datetime import datetime
from typing import List

from metadevdroid.memory.schemas import EvaluationDimension, EvaluationRubric


def get_default_code_agent_rubric() -> EvaluationRubric:
    """Get default evaluation rubric for code agents."""
    
    dimensions = [
        EvaluationDimension(
            name="code_quality",
            description="Evaluates code structure, readability, and best practices",
            weight=0.3,
            scoring_rubric={
                "excellent": 1.0,
                "good": 0.8,
                "acceptable": 0.6,
                "poor": 0.3,
                "unacceptable": 0.0,
            },
            thresholds={
                "critical": 0.5,
                "warning": 0.7,
                "good": 0.8,
            },
        ),
        EvaluationDimension(
            name="functionality",
            description="Evaluates whether the code meets the specified requirements",
            weight=0.4,
            scoring_rubric={
                "fully_functional": 1.0,
                "mostly_functional": 0.8,
                "partially_functional": 0.5,
                "barely_functional": 0.2,
                "non_functional": 0.0,
            },
            thresholds={
                "critical": 0.6,
                "warning": 0.8,
                "good": 0.9,
            },
        ),
        EvaluationDimension(
            name="efficiency",
            description="Evaluates code performance and resource usage",
            weight=0.2,
            scoring_rubric={
                "highly_efficient": 1.0,
                "efficient": 0.8,
                "acceptable": 0.6,
                "inefficient": 0.3,
                "highly_inefficient": 0.0,
            },
            thresholds={
                "critical": 0.5,
                "warning": 0.7,
                "good": 0.8,
            },
        ),
        EvaluationDimension(
            name="maintainability",
            description="Evaluates code maintainability, documentation, and extensibility",
            weight=0.1,
            scoring_rubric={
                "highly_maintainable": 1.0,
                "maintainable": 0.8,
                "acceptable": 0.6,
                "hard_to_maintain": 0.3,
                "unmaintainable": 0.0,
            },
            thresholds={
                "critical": 0.5,
                "warning": 0.7,
                "good": 0.8,
            },
        ),
    ]
    
    return EvaluationRubric(
        name="Code Agent Evaluation",
        description="Comprehensive evaluation rubric for code generation agents",
        dimensions=dimensions,
        version="1.0",
        created_at=datetime.utcnow(),
        updated_at=datetime.utcnow(),
    )


def get_default_analysis_agent_rubric() -> EvaluationRubric:
    """Get default evaluation rubric for analysis agents."""
    
    dimensions = [
        EvaluationDimension(
            name="accuracy",
            description="Evaluates the accuracy and correctness of analysis results",
            weight=0.4,
            scoring_rubric={
                "highly_accurate": 1.0,
                "accurate": 0.8,
                "mostly_accurate": 0.6,
                "somewhat_inaccurate": 0.3,
                "highly_inaccurate": 0.0,
            },
            thresholds={
                "critical": 0.6,
                "warning": 0.8,
                "good": 0.9,
            },
        ),
        EvaluationDimension(
            name="completeness",
            description="Evaluates whether the analysis covers all relevant aspects",
            weight=0.3,
            scoring_rubric={
                "comprehensive": 1.0,
                "mostly_complete": 0.8,
                "adequate": 0.6,
                "incomplete": 0.3,
                "very_incomplete": 0.0,
            },
            thresholds={
                "critical": 0.5,
                "warning": 0.7,
                "good": 0.8,
            },
        ),
        EvaluationDimension(
            name="clarity",
            description="Evaluates the clarity and understandability of the analysis",
            weight=0.2,
            scoring_rubric={
                "very_clear": 1.0,
                "clear": 0.8,
                "understandable": 0.6,
                "confusing": 0.3,
                "very_confusing": 0.0,
            },
            thresholds={
                "critical": 0.5,
                "warning": 0.7,
                "good": 0.8,
            },
        ),
        EvaluationDimension(
            name="insights",
            description="Evaluates the quality and usefulness of insights provided",
            weight=0.1,
            scoring_rubric={
                "highly_insightful": 1.0,
                "insightful": 0.8,
                "moderately_insightful": 0.6,
                "somewhat_insightful": 0.3,
                "not_insightful": 0.0,
            },
            thresholds={
                "critical": 0.5,
                "warning": 0.7,
                "good": 0.8,
            },
        ),
    ]
    
    return EvaluationRubric(
        name="Analysis Agent Evaluation",
        description="Evaluation rubric for data analysis and research agents",
        dimensions=dimensions,
        version="1.0",
        created_at=datetime.utcnow(),
        updated_at=datetime.utcnow(),
    )


def get_default_planning_agent_rubric() -> EvaluationRubric:
    """Get default evaluation rubric for planning agents."""
    
    dimensions = [
        EvaluationDimension(
            name="feasibility",
            description="Evaluates whether the plan is realistic and achievable",
            weight=0.35,
            scoring_rubric={
                "highly_feasible": 1.0,
                "feasible": 0.8,
                "mostly_feasible": 0.6,
                "questionable": 0.3,
                "infeasible": 0.0,
            },
            thresholds={
                "critical": 0.6,
                "warning": 0.8,
                "good": 0.9,
            },
        ),
        EvaluationDimension(
            name="completeness",
            description="Evaluates whether the plan covers all necessary steps and requirements",
            weight=0.3,
            scoring_rubric={
                "complete": 1.0,
                "mostly_complete": 0.8,
                "adequate": 0.6,
                "incomplete": 0.3,
                "very_incomplete": 0.0,
            },
            thresholds={
                "critical": 0.6,
                "warning": 0.8,
                "good": 0.9,
            },
        ),
        EvaluationDimension(
            name="logical_flow",
            description="Evaluates the logical sequencing and dependencies of plan steps",
            weight=0.25,
            scoring_rubric={
                "highly_logical": 1.0,
                "logical": 0.8,
                "mostly_logical": 0.6,
                "somewhat_logical": 0.3,
                "illogical": 0.0,
            },
            thresholds={
                "critical": 0.5,
                "warning": 0.7,
                "good": 0.8,
            },
        ),
        EvaluationDimension(
            name="detail_level",
            description="Evaluates the appropriate level of detail in the plan",
            weight=0.1,
            scoring_rubric={
                "well_detailed": 1.0,
                "appropriately_detailed": 0.8,
                "adequately_detailed": 0.6,
                "under_detailed": 0.3,
                "over_detailed": 0.0,
            },
            thresholds={
                "critical": 0.5,
                "warning": 0.7,
                "good": 0.8,
            },
        ),
    ]
    
    return EvaluationRubric(
        name="Planning Agent Evaluation",
        description="Evaluation rubric for planning and strategy agents",
        dimensions=dimensions,
        version="1.0",
        created_at=datetime.utcnow(),
        updated_at=datetime.utcnow(),
    )


def get_all_default_rubrics() -> List[EvaluationRubric]:
    """Get all default evaluation rubrics."""
    return [
        get_default_code_agent_rubric(),
        get_default_analysis_agent_rubric(),
        get_default_planning_agent_rubric(),
    ]