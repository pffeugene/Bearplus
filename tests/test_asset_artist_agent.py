import pytest

from app.agents.asset_artist import AssetArtistAgent
from app.diffusion import DiffusionClient
from app.llm import LLMClient
from app.schemas.asset_artist import AssetArtistRunRequest
from app.shared_memory import SharedMemory
from app.storage import InMemoryObjectStorage


class FlakyLLM(LLMClient):
    def __init__(self, responses: list[str]) -> None:
        self._responses = responses
        self.calls = 0

    async def complete(self, *, system_prompt: str, user_prompt: str, temperature: float = 0.2) -> str:
        self.calls += 1
        resp = self._responses.pop(0)
        if resp == "__error__":
            raise RuntimeError("boom")
        return resp


class FakeDiffusion(DiffusionClient):
    def __init__(self, fail: bool = False) -> None:
        self.fail = fail
        self.calls = 0

    async def render_png(self, *, prompt: str, size_px: int = 512) -> bytes:
        self.calls += 1
        if self.fail:
            raise RuntimeError("render failed")
        return b"png-bytes"


@pytest.mark.asyncio
async def test_agent_persists_manifest_and_renders_placeholders() -> None:
    llm = FlakyLLM(
        [
            '{"taskId":"x","assets":[{"assetId":"app-icon","type":"icon","usageContext":"App icon","generationPrompt":"A minimal icon","description":"desc","generationParams":{"style":"flat","aspectRatio":"1:1","sizePx":512}}],"warnings":[]}'
        ]
    )
    diffusion = FakeDiffusion()
    storage = InMemoryObjectStorage()
    memory = SharedMemory()

    agent = AssetArtistAgent(llm=llm, diffusion=diffusion, storage=storage, shared_memory=memory)

    manifest = await agent.run(
        task_id="t1",
        request=AssetArtistRunRequest(projectBrief="brief", brandKeywords=["modern"], platformTargets=["web"]),
    )

    assert manifest.task_id == "t1"
    assert manifest.assets[0].cdn_uri is not None
    assert manifest.assets[0].placeholder_base64 is not None
    assert manifest.assets[0].placeholder_base64.startswith("data:image/png;base64,")

    persisted = await memory.get("asset-manifest:t1")
    assert persisted is not None
    assert persisted["taskId"] == "t1"


@pytest.mark.asyncio
async def test_agent_retries_llm_then_succeeds() -> None:
    llm = FlakyLLM(
        [
            "__error__",
            '{"taskId":"x","assets":[{"assetId":"logo","type":"logo","usageContext":"Header","generationPrompt":"A logo","description":"d","generationParams":{"style":"flat","aspectRatio":"1:1","sizePx":512}}],"warnings":[]}',
        ]
    )
    storage = InMemoryObjectStorage()
    memory = SharedMemory()

    agent = AssetArtistAgent(llm=llm, diffusion=None, storage=storage, shared_memory=memory)
    manifest = await agent.run(task_id="t2", request=AssetArtistRunRequest(projectBrief="brief"))

    assert llm.calls == 2
    assert manifest.assets[0].asset_id == "logo"


@pytest.mark.asyncio
async def test_agent_falls_back_when_diffusion_fails() -> None:
    llm = FlakyLLM(
        [
            '{"taskId":"x","assets":[{"assetId":"hero-illustration","type":"illustration","usageContext":"Landing hero","generationPrompt":"Hero","description":"d","generationParams":{"style":"flat","aspectRatio":"16:9","sizePx":512}}],"warnings":[]}'
        ]
    )
    diffusion = FakeDiffusion(fail=True)
    storage = InMemoryObjectStorage()
    memory = SharedMemory()

    agent = AssetArtistAgent(llm=llm, diffusion=diffusion, storage=storage, shared_memory=memory)
    manifest = await agent.run(task_id="t3", request=AssetArtistRunRequest(projectBrief="brief"))

    assert manifest.assets[0].cdn_uri is None
    assert manifest.assets[0].placeholder_base64 is None
    assert any("render failed" in w for w in manifest.warnings)
