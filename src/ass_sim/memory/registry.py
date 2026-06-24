"""Per-agent memory registry enforcing isolation (PRD §10, §11 information walls).

There is **no shared global memory** — that is the point of the study. Each agent
owns private episodic + working memory under ``namespace=citizen:<id>``. The registry
is the single place that constructs them, so a test can assert no cross-agent reads.
Memory tiers are toggleable for ablations (no-memory / STM-only / STM+LTM).
"""

from __future__ import annotations

from dataclasses import dataclass

from .embedding import Embedder, HashingEmbedder
from .episodic import EpisodicMemory
from .working import WorkingMemory


@dataclass(frozen=True)
class MemoryConfig:
    """Toggles for memory ablations (PRD §10.5)."""

    enable_ltm: bool = True
    enable_stm: bool = True
    enable_reflection: bool = True


@dataclass(frozen=True)
class AgentMemory:
    """One agent's private memory pair (either tier may be disabled)."""

    ltm: EpisodicMemory | None
    stm: WorkingMemory | None


class MemoryStore:
    """Owns and isolates every agent's memory."""

    def __init__(
        self, config: MemoryConfig | None = None, *, embedder: Embedder | None = None
    ) -> None:
        self.config = config or MemoryConfig()
        self._embedder = embedder or HashingEmbedder()
        self._by_agent: dict[str, AgentMemory] = {}

    def register(self, agent_id: str) -> AgentMemory:
        """Create isolated memory for *agent_id* (idempotent)."""
        if agent_id in self._by_agent:
            return self._by_agent[agent_id]
        ltm = (
            EpisodicMemory(f"citizen:{agent_id}", embedder=self._embedder)
            if self.config.enable_ltm
            else None
        )
        stm = WorkingMemory() if self.config.enable_stm else None
        memory = AgentMemory(ltm=ltm, stm=stm)
        self._by_agent[agent_id] = memory
        return memory

    def get(self, agent_id: str) -> AgentMemory:
        """Return *agent_id*'s memory; raise if unregistered (no silent cross-agent default)."""
        if agent_id not in self._by_agent:
            raise KeyError(f"no memory registered for agent {agent_id!r}")
        return self._by_agent[agent_id]

    @property
    def agent_ids(self) -> tuple[str, ...]:
        return tuple(self._by_agent)
