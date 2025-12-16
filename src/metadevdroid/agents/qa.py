from __future__ import annotations

import json
import re
from typing import Any

from ..llm import LLMClient
from ..memory.shared import SharedMemory
from .base import AgentResult, RunContext


def _extract_json(text: str) -> dict[str, Any] | None:
    match = re.search(r"\{.*\}", text, flags=re.DOTALL)
    if not match:
        return None
    try:
        return json.loads(match.group(0))
    except json.JSONDecodeError:
        return None


class QAEngineerAgent:
    name = "qa"

    def __init__(self, llm: LLMClient, memory: SharedMemory) -> None:
        self.llm = llm
        self.memory = memory

    def run(self, ctx: RunContext) -> AgentResult:
        app_name = ctx.app_spec.get("app_name") or ctx.app_spec.get("name") or "AndroidApp"
        prompt = (
            "You are a QA engineer. Produce a concise, actionable QA test checklist for an Android release. "
            "Return JSON with keys: qa_summary (string) and qa_checklist (array of strings).\n\n"
            f"App: {app_name}\n"
            f"Spec: {json.dumps(ctx.app_spec, sort_keys=True)}\n"
        )

        llm_text = self.llm.complete(prompt)
        parsed = _extract_json(llm_text)
        if parsed and isinstance(parsed.get("qa_checklist"), list):
            output: dict[str, Any] = {
                "qa_summary": str(parsed.get("qa_summary") or ""),
                "qa_checklist": [str(x) for x in parsed.get("qa_checklist")],
            }
            logs = ["QA checklist generated via LLM."]
        else:
            output = {
                "qa_summary": "Basic Android regression + smoke coverage.",
                "qa_checklist": [
                    "Install from clean device/emulator, verify first-run experience.",
                    "Sign-in / sign-up flows (happy + error paths).",
                    "Critical navigation paths, deep links, and back stack.",
                    "Offline mode / airplane mode behaviors.",
                    "Crash-free session check; verify logs and ANR baseline.",
                ],
                "llm_raw": llm_text,
            }
            logs = ["QA checklist generated via deterministic fallback."]

        artifacts = {"prompt": prompt}
        self.memory.write_agent_output(ctx.run_id, self.name, output=output, artifacts=artifacts)
        return AgentResult(
            run_id=ctx.run_id, agent_name=self.name, output=output, artifacts=artifacts, logs=logs
        )
