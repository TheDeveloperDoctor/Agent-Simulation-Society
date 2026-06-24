"""Trace persistence — the canonical, replayable record of a run (PRD §14).

Writes one JSONL line per tick (phase hops, summary, message edges, outcomes) plus a
final state line. A recorded trace can be re-rendered without re-calling any LLM.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from ..orchestration.runner import SimulationResult

_RUNS_DIR = "runs"


def write_trace(result: SimulationResult, *, runs_dir: str | Path = _RUNS_DIR) -> Path:
    """Write ``runs/<run_id>/trace.jsonl`` and return its path."""
    out_dir = Path(runs_dir) / result.run_id
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / "trace.jsonl"
    with path.open("w", encoding="utf-8") as handle:
        for tick in result.ticks:
            handle.write(json.dumps(_tick_line(tick), default=str) + "\n")
        handle.write(json.dumps(_final_line(result), default=str) + "\n")
    return path


def _tick_line(tick: Any) -> dict[str, Any]:
    return {
        "kind": "tick",
        "tick": tick.index,
        "phase": tick.phase,
        "summary": tick.summary,
        "hops": tick.hops,
        "edges": tick.edges,
        "outcomes": tick.outcomes,
        "illegal_attempts": tick.illegal_attempts,
    }


def _final_line(result: SimulationResult) -> dict[str, Any]:
    return {
        "kind": "final",
        "run_id": result.run_id,
        "scenario": result.scenario,
        "winner": result.winner,
        "state": result.final_state,
    }
