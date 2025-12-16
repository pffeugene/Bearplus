from __future__ import annotations

import json
import re
import time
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


def _default_plan(app_spec: dict[str, Any], qa: dict[str, Any] | None) -> dict[str, Any]:
    app_name = app_spec.get("app_name") or app_spec.get("name") or "AndroidApp"
    package_name = app_spec.get("package_name") or "com.example.app"
    qa_checklist = (qa or {}).get("qa_checklist") or []

    return {
        "target": "android",
        "app": {"app_name": app_name, "package_name": package_name},
        "android_ci_cd_plan": [
            "Lint + unit tests: ./gradlew lint test",
            "Assemble release: ./gradlew assembleRelease (APK) or bundleRelease (AAB)",
            "Run instrumentation tests (optional): ./gradlew connectedCheck",
            "Upload artifacts to CI (APK/AAB + mapping.txt + test reports)",
        ],
        "build_pipeline_steps": [
            "Checkout + JDK setup",
            "Gradle cache restore",
            "Static analysis (lint, detekt/ktlint if configured)",
            "Unit tests",
            "Build signed release (AAB preferred)",
            "Upload mapping/obfuscation artifacts",
            "Create Git tag + GitHub/GitLab Release notes",
        ],
        "apk_signing_guidance": {
            "keystore": {
                "ANDROID_KEYSTORE_BASE64": "base64-encoded .jks",
                "ANDROID_KEYSTORE_PASSWORD": "keystore password",
                "ANDROID_KEY_ALIAS": "key alias",
                "ANDROID_KEY_PASSWORD": "key password",
            },
            "gradle": [
                "Decode keystore in CI to $HOME/keystore.jks",
                "Configure signingConfigs.release in app/build.gradle(.kts)",
                "Avoid committing keystore; use CI secrets",
            ],
        },
        "store_deployment_checklist": [
            "Confirm versionCode/versionName bump and release notes.",
            "Validate signing + upload key (Play App Signing).",
            "Upload AAB to internal testing track.",
            "Run pre-launch report + sanity check critical flows.",
            "Promote to staged rollout; monitor crash-free users and ANRs.",
            "Verify R8 mapping uploaded for crash deobfuscation.",
        ],
        "qa_inputs": {"qa_checklist": qa_checklist},
    }


class DevOpsAgent:
    name = "devops"

    def __init__(self, llm: LLMClient, memory: SharedMemory) -> None:
        self.llm = llm
        self.memory = memory

    def run(self, ctx: RunContext) -> AgentResult:
        qa_output = None
        if "qa" in ctx.prior_outputs and isinstance(ctx.prior_outputs["qa"], dict):
            qa_output = ctx.prior_outputs["qa"]
        else:
            saved = self.memory.read_agent_output(ctx.run_id, "qa")
            if saved:
                qa_output = saved.get("output")

        prompt = (
            "You are a DevOps engineer focused on Android CI/CD shipping. "
            "Given the app spec and QA output, produce a release plan. "
            "Return JSON with keys: android_ci_cd_plan (array), build_pipeline_steps (array), "
            "apk_signing_guidance (object), store_deployment_checklist (array), sops (array of objects with name,text).\n\n"
            f"App spec: {json.dumps(ctx.app_spec, sort_keys=True)}\n"
            f"QA output: {json.dumps(qa_output or {}, sort_keys=True)}\n"
        )

        llm_text = self.llm.complete(prompt)
        parsed = _extract_json(llm_text) or {}

        plan = _default_plan(ctx.app_spec, qa_output)
        logs: list[str] = []

        for key in [
            "android_ci_cd_plan",
            "build_pipeline_steps",
            "apk_signing_guidance",
            "store_deployment_checklist",
        ]:
            if key in parsed:
                plan[key] = parsed[key]

        plan["generated_at"] = time.time()

        plan_id = self.memory.write_release_plan(ctx.run_id, plan)

        sops = parsed.get("sops")
        if isinstance(sops, list):
            for item in sops:
                if not isinstance(item, dict):
                    continue
                name = item.get("name")
                text = item.get("text")
                if isinstance(name, str) and isinstance(text, str) and name.strip() and text.strip():
                    self.memory.upsert_sop(name=name.strip(), text=text.strip(), metadata={"run_id": ctx.run_id})
        else:
            self.memory.upsert_sop(
                name="Android APK/AAB signing",
                text=(
                    "Store keystore as CI secret (base64). Decode to a file during the pipeline. "
                    "Use Gradle signingConfigs.release wired to env vars. Never commit the keystore."
                ),
                metadata={"run_id": ctx.run_id},
            )
            self.memory.upsert_sop(
                name="Google Play deploy (checklist)",
                text=(
                    "Prefer AAB. Upload to internal testing first, validate pre-launch report, then staged rollout. "
                    "Monitor crash/ANR metrics; keep mapping.txt for deobfuscation."
                ),
                metadata={"run_id": ctx.run_id},
            )

        trigger_key = f"pipeline:android:ship:{ctx.run_id}"
        self.memory.triggers.set_trigger(
            trigger_key,
            {
                "run_id": ctx.run_id,
                "release_plan_id": plan_id,
                "status": "requested",
                "requested_at": time.time(),
            },
            ttl_seconds=60 * 60,
        )

        output: dict[str, Any] = {
            "release_plan_id": plan_id,
            "release_plan": plan,
            "pipeline_trigger_key": trigger_key,
        }
        artifacts: dict[str, Any] = {"prompt": prompt, "llm_raw": llm_text}

        self.memory.write_agent_output(ctx.run_id, self.name, output=output, artifacts=artifacts)

        logs.append("DevOps release plan persisted to SharedMemory (SQLite).")
        logs.append("SOP documents persisted to SharedMemory (Chroma-like store).")
        logs.append("Pipeline trigger persisted to SharedMemory (Redis-like store).")

        return AgentResult(
            run_id=ctx.run_id,
            agent_name=self.name,
            output=output,
            artifacts=artifacts,
            logs=logs,
        )
