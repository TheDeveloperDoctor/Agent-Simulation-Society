"""Assemble one tick as a weaveflow Pipeline of phase bridges (PRD §7.2).

``tick = Pipeline([perceive, decide, route, world, referee, remember, observe])`` where
each phase is a ``from_callable`` bridge over pure Python (NOT LangChain) and ``decide``
fans out over the citizen population with ``Parallel``. The builder constructs the
citizens, memory store, router, and referee from a validated config.
"""

from __future__ import annotations

import random
from collections.abc import Callable
from dataclasses import dataclass
from functools import partial
from typing import Any

from weaveflow import BaseAgent, DataType, Pipeline, from_callable

from ..agents.citizen import make_citizen
from ..config import ExperimentConfig
from ..llm.adapters import resolve_llm
from ..memory.registry import MemoryConfig, MemoryStore
from ..protocol.messages import RouterConfig
from ..protocol.router import MessageRouter
from ..world.referee import Referee
from ..world.scenarios import get_scenario
from ..world.scenarios.base import BaseScenario
from . import phases
from .phases import TickDeps

_SYNC_PHASES = (
    ("perceive", phases.perceive),
    ("route", phases.route),
    ("world", phases.world),
    ("referee", phases.referee),
    ("remember", phases.remember),
    ("observe", phases.observe),
)


@dataclass(frozen=True)
class TickGraph:
    """The compiled tick pipeline plus the dependencies the runner needs."""

    pipeline: Pipeline
    deps: TickDeps
    scenario: BaseScenario
    memory_store: MemoryStore


def build_tick(config: ExperimentConfig, *, backend_override: str | None = None) -> TickGraph:
    """Compile the tick pipeline and all agents/memory/protocol for *config*."""
    scenario = get_scenario(config.scenario)
    memory_store = MemoryStore(MemoryConfig(**config.memory.model_dump()))
    citizens = {
        spec.id: make_citizen(
            agent_id=spec.id,
            scenario=str(config.scenario),
            brain=resolve_llm(
                spec.llm, scenario=config.scenario, backend_override=backend_override
            ),
            memory_store=memory_store,
            reflect=config.memory.enable_reflection,
        )
        for spec in config.agents
    }
    deps = TickDeps(
        scenario=scenario,
        referee=Referee(scenario),
        router=MessageRouter(RouterConfig(**config.protocol.model_dump())),
        memory_store=memory_store,
        citizens=citizens,
        rng=random.Random(config.seed),
        concurrency=config.concurrency,
    )
    return TickGraph(
        pipeline=_compile_pipeline(deps),
        deps=deps,
        scenario=scenario,
        memory_store=memory_store,
    )


def _compile_pipeline(deps: TickDeps) -> Pipeline:
    perceive_b = _bridge("perceive", partial(phases.perceive, deps))
    decide_b = _bridge("decide", partial(phases.decide, deps))
    bridges = [perceive_b, decide_b]
    for name, fn in _SYNC_PHASES[1:]:
        bridges.append(_bridge(name, partial(fn, deps)))
    return Pipeline(bridges, name="tick", tags=("orchestration",))


def _bridge(name: str, fn: Callable[[dict[str, Any]], Any]) -> BaseAgent:
    return from_callable(
        fn,
        name=name,
        input=DataType.STRUCTURED_JSON,
        output=DataType.STRUCTURED_JSON,
        tags=("phase",),
    )
