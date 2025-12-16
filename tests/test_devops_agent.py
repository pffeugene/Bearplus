from __future__ import annotations

import json

from fastapi.testclient import TestClient

from metadevdroid.api.app import app, get_orchestrator
from metadevdroid.memory.shared import SharedMemory, SharedMemoryConfig
from metadevdroid.orchestrator import Orchestrator


class MockLLM:
    def __init__(self) -> None:
        self.prompts: list[str] = []

    def complete(self, prompt: str) -> str:
        self.prompts.append(prompt)
        if "You are a QA engineer" in prompt:
            return json.dumps(
                {
                    "qa_summary": "QA_MARKER: smoke + regression",
                    "qa_checklist": ["QA_ITEM_1", "QA_ITEM_2"],
                }
            )
        if "You are a DevOps engineer" in prompt:
            return json.dumps(
                {
                    "android_ci_cd_plan": ["CI_STEP"],
                    "build_pipeline_steps": ["PIPELINE_STEP"],
                    "apk_signing_guidance": {"note": "Use env vars"},
                    "store_deployment_checklist": ["DEPLOY_STEP"],
                    "sops": [
                        {"name": "SOP: Signing", "text": "Keep keystore in CI secrets."},
                        {"name": "SOP: Google Play", "text": "Use internal testing before rollout."},
                    ],
                }
            )
        return json.dumps({"unexpected_prompt": prompt[:50]})


def _new_memory(tmp_path) -> SharedMemory:
    config = SharedMemoryConfig(sqlite_path=str(tmp_path / "shared.sqlite"))
    return SharedMemory(config=config)


def test_orchestrator_runs_devops_after_qa_and_reads_prior_outputs(tmp_path):
    llm = MockLLM()
    memory = _new_memory(tmp_path)
    orch = Orchestrator(memory=memory, llm=llm)

    result = orch.ship_android_release(
        run_id="run-1",
        app_spec={"app_name": "MyApp", "package_name": "com.example.myapp"},
    )

    assert result["qa"]["agent_name"] == "qa"
    assert "QA_MARKER" in result["qa"]["output"]["qa_summary"]

    assert result["devops"]["agent_name"] == "devops"
    plan = result["devops"]["output"]["release_plan"]
    assert plan["android_ci_cd_plan"] == ["CI_STEP"]

    devops_prompt = [p for p in llm.prompts if "You are a DevOps engineer" in p][0]
    assert "QA_MARKER" in devops_prompt


def test_shared_memory_writes_release_plan_sops_and_trigger(tmp_path):
    llm = MockLLM()
    memory = _new_memory(tmp_path)
    orch = Orchestrator(memory=memory, llm=llm)

    result = orch.ship_android_release(run_id="run-2", app_spec={"app_name": "MyApp"})
    plan_id = result["devops"]["output"]["release_plan_id"]

    plans = memory.list_release_plans("run-2")
    assert len(plans) == 1
    assert plans[0]["id"] == plan_id

    sops = memory.list_sops()
    names = {s["name"] for s in sops}
    assert "SOP: Signing" in names
    assert "SOP: Google Play" in names

    trigger_key = result["devops"]["output"]["pipeline_trigger_key"]
    trigger = memory.triggers.get_trigger(trigger_key)
    assert trigger is not None
    assert trigger["run_id"] == "run-2"
    assert trigger["release_plan_id"] == plan_id


def test_http_contract_post_agents_devops_ship(tmp_path):
    llm = MockLLM()
    memory = _new_memory(tmp_path)
    orch = Orchestrator(memory=memory, llm=llm)

    app.dependency_overrides[get_orchestrator] = lambda: orch
    try:
        client = TestClient(app)
        resp = client.post(
            "/agents/devops/ship",
            json={"run_id": "run-3", "app_spec": {"app_name": "MyApp"}},
        )
        assert resp.status_code == 200
        body = resp.json()
        assert body["run_id"] == "run-3"
        assert body["qa"]["agent_name"] == "qa"
        assert body["devops"]["agent_name"] == "devops"
        assert "release_plan_id" in body["devops"]["output"]
        assert "pipeline_trigger_key" in body["devops"]["output"]
    finally:
        app.dependency_overrides.clear()
