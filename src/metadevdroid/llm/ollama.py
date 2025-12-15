from __future__ import annotations

import os
from dataclasses import dataclass

import httpx


@dataclass
class OllamaLLM:
    """Ollama HTTP API wrapper.

    Tests mock `generate` (or inject a fake LLM into RuntimeServices).
    """

    model: str = "llama3"
    base_url: str = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")

    async def generate(self, prompt: str) -> str:
        async with httpx.AsyncClient(base_url=self.base_url, timeout=120.0) as client:
            res = await client.post(
                "/api/generate",
                json={
                    "model": self.model,
                    "prompt": prompt,
                    "stream": False,
                },
            )
            res.raise_for_status()
            data = res.json()
            if isinstance(data, dict) and "response" in data:
                return str(data["response"])
            raise ValueError(f"Unexpected Ollama response: {data}")
