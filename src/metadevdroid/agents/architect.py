from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any, Dict, List

from metadevdroid.agents.templates import ARCHITECT_BLUEPRINT_TEMPLATE
from metadevdroid.graph.langgraph_compat import StateGraph
from metadevdroid.shared_memory import MEMORY_KEYS, SharedMemory
from metadevdroid.storage.vector_store import deterministic_embedding


_BLUEPRINT_KIND = "architecture_blueprint_markdown"


def _extract_components(markdown: str) -> List[str]:
    m = re.search(r"^##\s+Components\s*$([\s\S]*?)(^##\s+|\Z)", markdown, flags=re.MULTILINE)
    if not m:
        # Fallback: treat second-level headings as components.
        headings = re.findall(r"^##\s+(.+)$", markdown, flags=re.MULTILINE)
        return [h.strip() for h in headings if h.strip() and h.strip().lower() != "components"]

    block = m.group(1)
    components: List[str] = []
    for line in block.splitlines():
        line = line.strip()
        if line.startswith("-"):
            item = line.lstrip("-").strip()
            if not item:
                continue
            # Support `name: description`
            name = item.split(":", 1)[0].strip()
            components.append(name)
    return components


@dataclass
class ArchitectAgent:
    name: str = "architect"

    def _build_prompt(self, *, market_outputs: str) -> str:
        market_outputs = (market_outputs or "").strip()
        return ARCHITECT_BLUEPRINT_TEMPLATE.format(market_outputs=market_outputs)

    def _build_graph(self, services: Any):
        graph = StateGraph()

        async def assemble_prompt(state: Dict[str, Any]) -> Dict[str, Any]:
            market_outputs = state["market_outputs"]
            prompt = self._build_prompt(market_outputs=market_outputs)
            state["prompt"] = prompt
            return state

        async def call_llm(state: Dict[str, Any]) -> Dict[str, Any]:
            prompt = state["prompt"]
            markdown = await services.llm.generate(prompt)
            state["blueprint_markdown"] = markdown
            return state

        async def persist(state: Dict[str, Any]) -> Dict[str, Any]:
            run_id = state["run_id"]
            markdown: str = state["blueprint_markdown"]

            blueprint_ref = services.artifact_store.save_markdown(
                run_id=run_id,
                kind=_BLUEPRINT_KIND,
                markdown=markdown,
                metadata={"agent": self.name},
            )

            components = _extract_components(markdown)
            collection = f"architect_components:{run_id}"
            ids = [f"{run_id}:{c}" for c in components]
            texts = [c for c in components]
            embeddings = [deterministic_embedding(c) for c in components]
            if components:
                services.vector_store.upsert_texts(
                    collection=collection,
                    ids=ids,
                    texts=texts,
                    embeddings=embeddings,
                )

            quickref = "\n".join(markdown.splitlines()[:40]).strip()
            quickref_key = f"architect:quickref:{run_id}"
            services.cache.set(quickref_key, quickref, ex_seconds=60 * 60 * 24)

            state["blueprint_ref"] = blueprint_ref
            state["vector_collection_ref"] = services.vector_store.get_collection_ref(collection)
            state["vector_ids"] = ids
            state["quickref_key"] = quickref_key
            return state

        graph.add_node("assemble_prompt", assemble_prompt)
        graph.add_node("call_llm", call_llm)
        graph.add_node("persist", persist)
        graph.set_entry_point("assemble_prompt")
        graph.set_finish_point("persist")
        graph.add_edge("assemble_prompt", "call_llm")
        graph.add_edge("call_llm", "persist")

        return graph.compile()

    async def run(self, *, run_id: str, memory: SharedMemory, services: Any) -> Dict[str, Any]:
        market_outputs = memory.get(MEMORY_KEYS.market_outputs, "")
        graph = self._build_graph(services)
        state = await graph({"run_id": run_id, "market_outputs": market_outputs})

        memory.set(MEMORY_KEYS.architect_prompt, state["prompt"])
        memory.set(MEMORY_KEYS.architect_blueprint_markdown, state["blueprint_markdown"])
        memory.set(MEMORY_KEYS.architect_blueprint_ref, state["blueprint_ref"])
        memory.set(
            MEMORY_KEYS.architect_component_vector_refs,
            {
                "collection": state["vector_collection_ref"],
                "ids": state["vector_ids"],
            },
        )
        memory.set(MEMORY_KEYS.architect_quickref_cache_key, state["quickref_key"])

        return {
            "blueprint_ref": state["blueprint_ref"],
            "component_vectors": {
                "collection": state["vector_collection_ref"],
                "ids": state["vector_ids"],
            },
            "quickref_key": state["quickref_key"],
        }
