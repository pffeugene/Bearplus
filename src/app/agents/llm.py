from __future__ import annotations

import json
from dataclasses import dataclass


class LLMError(RuntimeError):
    pass


class LLMClient:
    async def complete(self, prompt: str) -> str:
        raise NotImplementedError


@dataclass
class StaticJsonLLMClient(LLMClient):
    """Deterministic LLM stub; returns a fixed JSON payload.

    Intended for tests or environments without an actual LLM.
    """

    payload: dict

    async def complete(self, prompt: str) -> str:
        _ = prompt
        return json.dumps(self.payload)
