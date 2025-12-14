from __future__ import annotations

from dataclasses import dataclass

from app.agents.monetization import MonetizationAgent
from app.agents.overseer import OverseerAgent
from app.shared_memory.contracts import MonetizationInput, MonetizationOutput


@dataclass
class OrchestratorDeps:
    overseer: OverseerAgent
    monetization: MonetizationAgent


class Orchestrator:
    """Minimal orchestrator with an explicit business viability workflow.

    This provides the wiring point requested in the ticket:
    - declares dependency on Overseer feedback
    - runs MonetizationAgent as part of a viability check
    """

    def __init__(self, deps: OrchestratorDeps) -> None:
        self._deps = deps

    async def run_business_viability_check(self, monetization_input: MonetizationInput) -> MonetizationOutput:
        overseer_feedback = await self._deps.overseer.run({"scenario_id": monetization_input.scenario_id})
        out = await self._deps.monetization.run(monetization_input, overseer_notes=overseer_feedback.notes)
        return out
