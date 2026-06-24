"""Per-agent working memory — a bounded buffer of this-game scratch notes (PRD §10.1).

Thin wrapper over weaveflow ``ShortTermMemory``: cheap, always in the prompt, cleared
at game end. Holds the agent's recent private reasoning, not world state.
"""

from __future__ import annotations

from weaveflow import ShortTermMemory

from ..constants import STM_CAPACITY


class WorkingMemory:
    """Bounded scratch buffer backed by weaveflow ShortTermMemory."""

    def __init__(self, capacity: int = STM_CAPACITY) -> None:
        self._capacity = capacity
        self._stm = ShortTermMemory(max_items=capacity)
        self._count = 0

    def add(self, note: str) -> None:
        """Append a non-empty scratch note."""
        if not note:
            return
        self._stm.remember(f"note:{self._count}", note)
        self._count += 1

    def dump(self) -> str:
        """Return recent notes in chronological order (newest last) as one block."""
        records = self._stm.recent(self._capacity)
        notes = [str(record.value) for record in records]
        return "\n".join(notes)

    def clear(self) -> None:
        """Reset the buffer (called at game end)."""
        self._stm = ShortTermMemory(max_items=self._capacity)
        self._count = 0
