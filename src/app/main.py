from __future__ import annotations

from app.agents.llm import StaticJsonLLMClient
from app.agents.monetization import MonetizationAgent, MonetizationAgentDeps
from app.agents.overseer import OverseerAgent
from app.api.app import create_app
from app.api.routes import monetization as monetization_routes
from app.data_providers.competitor_pricing import CompetitorPricingProvider
from app.data_providers.exchange_rates import CurrencyConverter, ExchangeRateProvider
from app.orchestrator.orchestrator import Orchestrator, OrchestratorDeps
from app.runtime.task_manager import TaskManager


def build_app():
    app = create_app()

    llm = StaticJsonLLMClient(payload={})
    competitor_provider = CompetitorPricingProvider()
    exchange_rates = ExchangeRateProvider()
    converter = CurrencyConverter(exchange_rates)

    monetization_agent = MonetizationAgent(
        MonetizationAgentDeps(llm=llm, competitor_provider=competitor_provider, currency_converter=converter)
    )

    orchestrator = Orchestrator(OrchestratorDeps(overseer=OverseerAgent(), monetization=monetization_agent))
    task_manager = TaskManager()

    app.state.orchestrator = orchestrator
    app.state.task_manager = task_manager

    app.dependency_overrides[monetization_routes.get_orchestrator] = lambda: app.state.orchestrator
    app.dependency_overrides[monetization_routes.get_task_manager] = lambda: app.state.task_manager

    return app


app = build_app()
