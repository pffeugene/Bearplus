from __future__ import annotations

from typing import Protocol


class LLMClient(Protocol):
    def complete(self, prompt: str) -> str: ...


class NoopLLM:
    def complete(self, prompt: str) -> str:
        import json

        return json.dumps(
            {
                "note": "No LLM configured; using deterministic fallback.",
                "raw_prompt_excerpt": prompt[:250],
            }
        )
