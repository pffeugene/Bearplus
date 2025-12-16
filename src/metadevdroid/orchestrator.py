from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from typing import Any

from .agents.devops import DevOpsAgent
from .agents.qa import QAEngineerAgent
from .agents.base import AgentResult, RunContext
from .llm import LLMClient
from .memory.shared import SharedMemory


class Orchestrator:
    def __init__(self, memory: SharedMemory, llm: LLMClient) -> None:
        self.memory = memory
        self.qa = QAEngineerAgent(llm=llm, memory=memory)
        self.devops = DevOpsAgent(llm=llm, memory=memory)
        self.stages = [[self.qa], [self.devops]]

    def _run_stage(self, stage_agents: list[Any], ctx: RunContext) -> list[AgentResult]:
        if len(stage_agents) == 1:
            return [stage_agents[0].run(ctx)]

        with ThreadPoolExecutor(max_workers=len(stage_agents)) as pool:
            futures = [pool.submit(agent.run, ctx) for agent in stage_agents]
            return [f.result() for f in futures]

    def ship_android_release(
        self, run_id: str, app_spec: dict[str, Any], force_rerun_qa: bool = False
    ) -> dict[str, Any]:
        results_by_agent: dict[str, dict[str, Any]] = {}
        prior_outputs: dict[str, Any] = {}

        qa_saved = None if force_rerun_qa else self.memory.read_agent_output(run_id, "qa")
        if qa_saved:
            qa_result_dict = {
                "run_id": run_id,
                "agent_name": "qa",
                "output": qa_saved["output"],
                "artifacts": qa_saved["artifacts"],
                "logs": ["Loaded QA output from SharedMemory."],
            }
        else:
            qa_ctx = RunContext(run_id=run_id, app_spec=app_spec, prior_outputs={})
            qa_result = self.qa.run(qa_ctx)
            qa_result_dict = qa_result.to_dict()

        results_by_agent["qa"] = qa_result_dict
        prior_outputs["qa"] = qa_result_dict["output"]

        for stage in self.stages[1:]:
            stage_ctx = RunContext(run_id=run_id, app_spec=app_spec, prior_outputs=prior_outputs)
            stage_results = self._run_stage(stage, stage_ctx)
            for res in stage_results:
                results_by_agent[res.agent_name] = res.to_dict()
                prior_outputs[res.agent_name] = res.output

        return {
            "run_id": run_id,
            "qa": results_by_agent["qa"],
            "devops": results_by_agent["devops"],
        }
