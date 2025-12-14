from __future__ import annotations

import abc


class LLMClient(abc.ABC):
    @abc.abstractmethod
    async def complete(self, *, system_prompt: str, user_prompt: str, temperature: float = 0.2) -> str:  # pragma: no cover
        raise NotImplementedError

    async def health(self) -> bool:
        return True
