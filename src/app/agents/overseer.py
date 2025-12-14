from __future__ import annotations

from pydantic import BaseModel, Field


class OverseerFeedback(BaseModel):
    viability_risk: float = Field(..., ge=0, le=1)
    notes: list[str] = Field(default_factory=list)


class OverseerAgent:
    """Minimal stub for dependency wiring.

    In a fuller system this would review a project holistically; for this ticket we keep
    it deterministic and mockable.
    """

    name = "overseer"

    async def run(self, input_data: dict) -> OverseerFeedback:
        _ = input_data
        return OverseerFeedback(viability_risk=0.25, notes=["Baseline viability review completed."])
