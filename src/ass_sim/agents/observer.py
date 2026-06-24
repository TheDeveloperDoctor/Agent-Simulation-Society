"""Observer — a read-only, non-participant summariser (PRD §6d).

The observer cannot influence world state (that would contaminate the experiment). It
produces a deterministic natural-language summary of a tick from the recorded turns and
log — cheap, reproducible, and free of LLM nondeterminism. An LLM-written summary is an
optional future variant behind the same interface.
"""

from __future__ import annotations

from ..protocol.router import GraphEdge
from ..schemas.models import AgentTurn


def summarize_tick(tick: int, turns: dict[str, AgentTurn], edges: list[GraphEdge]) -> str:
    """One-line, deterministic description of what happened this tick."""
    actors = sorted(aid for aid, t in turns.items() if t.actions)
    secret = sum(1 for edge in edges if edge.channel == "secret")
    public = len(edges) - secret
    headline = _headline(turns)
    return (
        f"Tick {tick}: {len(actors)} agents acted; "
        f"{public} public / {secret} secret messages. {headline}"
    )


def _headline(turns: dict[str, AgentTurn]) -> str:
    for aid, turn in sorted(turns.items()):
        for action in turn.actions:
            target = f" -> {action.target}" if action.target else ""
            return f"e.g. {aid} {action.type}{target}."
    return "No actions taken."
