from __future__ import annotations

import abc


class DiffusionClient(abc.ABC):
    @abc.abstractmethod
    async def render_png(self, *, prompt: str, size_px: int = 512) -> bytes:  # pragma: no cover
        raise NotImplementedError

    async def health(self) -> bool:
        return True
