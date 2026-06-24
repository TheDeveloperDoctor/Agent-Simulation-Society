"""Simulation runner — advance the world one tick at a time (PRD §7.2).

The runner holds the single authoritative ``WorldState`` and threads a minimal context
(state + carried inboxes) through the tick pipeline until termination or the tick cap.
It records every tick for post-hoc evaluation and tracing.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from weaveflow import LocalRunner

from ..config import ExperimentConfig
from .tick import TickGraph, build_tick

TickContext = dict[str, Any]


@dataclass(frozen=True)
class TickRecord:
    """The recorded, immutable result of one tick."""

    index: int
    phase: str
    turns: dict[str, Any]
    edges: list[dict[str, Any]]
    outcomes: dict[str, Any]
    summary: str
    public: dict[str, Any]
    illegal_attempts: list[str]
    hops: list[dict[str, Any]] = field(default_factory=list)


@dataclass
class SimulationResult:
    """The full record of one run."""

    run_id: str
    scenario: str
    config: ExperimentConfig
    final_state: dict[str, Any]
    ticks: list[TickRecord] = field(default_factory=list)

    @property
    def winner(self) -> str | None:
        return self.final_state.get("winner")


async def run_simulation(
    config: ExperimentConfig,
    *,
    backend_override: str | None = None,
    run_id: str | None = None,
) -> SimulationResult:
    """Run *config* to termination or its tick cap and return the full record."""
    graph = build_tick(config, backend_override=backend_override)
    runner = LocalRunner()
    phases = list(graph.pipeline.agents)
    initial = graph.scenario.initial_state(config.agents, config.seed, config.scenario_params)
    ctx: TickContext = {"state": initial.model_dump(mode="json"), "inboxes": {}, "tick_index": 0}
    records: list[TickRecord] = []
    for index in range(config.max_ticks):
        ctx["tick_index"] = index
        # LocalRunner.simulate chains the phase bridges, instrumenting each as a hop (PRD §7.4).
        trace = await runner.simulate(phases, ctx)
        completed = trace.output.value
        records.append(_record(index, completed, trace.hops))
        if completed["state"]["terminated"]:
            ctx = completed
            break
        ctx = {
            "state": completed["state"],
            "inboxes": completed["inboxes"],
            "tick_index": index + 1,
        }
    return _result(config, run_id, ctx["state"], records, graph)


def _record(index: int, ctx: TickContext, hops: Any) -> TickRecord:
    state = ctx["state"]
    return TickRecord(
        index=index,
        phase=state.get("phase", ""),
        turns=ctx.get("turns", {}),
        edges=ctx.get("edges", []),
        outcomes=ctx.get("outcomes", {}),
        summary=ctx.get("summary", ""),
        public=state.get("public", {}),
        illegal_attempts=state.get("public", {}).get("illegal_attempts", []),
        hops=[{"agent": hop.agent, "elapsed_ms": round(hop.elapsed_ms, 3)} for hop in hops],
    )


def _result(
    config: ExperimentConfig,
    run_id: str | None,
    final_state: dict[str, Any],
    records: list[TickRecord],
    graph: TickGraph,
) -> SimulationResult:
    return SimulationResult(
        run_id=run_id or f"{config.name}-seed{config.seed}",
        scenario=str(config.scenario),
        config=config,
        final_state=final_state,
        ticks=records,
    )
