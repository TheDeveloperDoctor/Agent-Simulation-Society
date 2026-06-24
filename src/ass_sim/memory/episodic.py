"""Per-agent episodic long-term memory — the research centerpiece (PRD §10.2-10.4).

Wraps weaveflow ``LongTermMemory`` (vector store) with a local embedder, salience,
and recency-weighted recall. Retrieval ranks by ``similarity x salience x recency``
so a betrayal three rounds ago can resurface without being verbatim in the prompt.

Memory is **private per agent**; isolation is enforced by the registry, never by
sharing instances. Top-k vector search is sub-linear — we never scan all memories
naively (PRD §10.2, §17).
"""

from __future__ import annotations

from dataclasses import dataclass

from weaveflow import LongTermMemory

from ..constants import (
    DEFAULT_SALIENCE,
    LTM_CAPACITY,
    RECALL_K,
    RECENCY_HALF_LIFE_TICKS,
)
from ..schemas.enums import MemoryKind
from ..schemas.models import MemoryRecord
from .embedding import Embedder, HashingEmbedder

_RECALL_FANOUT = 4  # over-fetch from the ANN index, then re-rank by salience x recency


@dataclass(frozen=True)
class _Entry:
    record: MemoryRecord
    embedding: list[float]


class EpisodicMemory:
    """Vector-backed autobiography for one agent."""

    def __init__(
        self,
        namespace: str,
        *,
        embedder: Embedder | None = None,
        capacity: int = LTM_CAPACITY,
    ) -> None:
        self.namespace = namespace
        self._embedder = embedder or HashingEmbedder()
        self._capacity = capacity
        self._ltm = LongTermMemory()
        self._entries: dict[str, _Entry] = {}
        self._seq = 0

    def __len__(self) -> int:
        return len(self._entries)

    def add(
        self,
        text: str,
        *,
        tick: int,
        kind: MemoryKind = MemoryKind.EPISODE,
        salience: float = DEFAULT_SALIENCE,
    ) -> None:
        """Embed and store one memory; evict the weakest if over capacity."""
        if not text:
            return
        key = f"m{self._seq}"
        self._seq += 1
        record = MemoryRecord(tick=tick, kind=kind, text=text, salience=salience)
        embedding = self._embedder.embed(text)
        self._ltm.remember_vector(key, record.model_dump(), embedding)
        self._entries[key] = _Entry(record=record, embedding=embedding)
        if len(self._entries) > self._capacity:
            self._evict(tick)

    def recall(self, cue: str, *, current_tick: int, k: int = RECALL_K) -> list[MemoryRecord]:
        """Return the top-k records most relevant to *cue* (similarity x salience x recency)."""
        if not self._entries:
            return []
        query = self._embedder.embed(cue)
        fetch = min(len(self._entries), k * _RECALL_FANOUT)
        scored = self._ltm.search(query, top_k=fetch)
        ranked = sorted(
            (self._rank(hit.record.key, hit.score, current_tick) for hit in scored),
            key=lambda pair: pair[0],
            reverse=True,
        )
        return [record for _, record in ranked[:k]]

    def _rank(self, key: str, similarity: float, current_tick: int) -> tuple[float, MemoryRecord]:
        entry = self._entries[key]
        score = similarity * entry.record.salience * _recency(current_tick, entry.record.tick)
        return score, entry.record

    def _evict(self, current_tick: int) -> None:
        """Drop the lowest salience x recency entry and rebuild the vector index."""
        weakest = min(
            self._entries,
            key=lambda key: (
                self._entries[key].record.salience
                * _recency(current_tick, self._entries[key].record.tick)
            ),
        )
        del self._entries[weakest]
        self._rebuild_index()

    def _rebuild_index(self) -> None:
        self._ltm = LongTermMemory()
        for key, entry in self._entries.items():
            self._ltm.remember_vector(key, entry.record.model_dump(), entry.embedding)


def _recency(current_tick: int, record_tick: int) -> float:
    """Exponential recency decay with a configurable half-life."""
    age = max(0, current_tick - record_tick)
    return float(0.5 ** (age / RECENCY_HALF_LIFE_TICKS))
