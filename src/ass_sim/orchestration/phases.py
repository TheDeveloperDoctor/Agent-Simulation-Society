"""Tick phases as pure context→context functions (PRD §7.2).

One tick threads a JSON-native ``TickContext`` dict through:
perceive → decide → route → world → referee → remember → observe. Each phase is wrapped
as a weaveflow ``from_callable`` bridge in :mod:`.tick`; ``decide`` runs the real
``Parallel`` fan-out over the acting citizens. Keeping the context JSON-native means the
whole tick is a valid ``STRUCTURED_JSON`` payload that weaveflow can validate and trace.
"""

from __future__ import annotations

import random
from dataclasses import dataclass
from typing import Any

from weaveflow import BaseAgent, DataType, Parallel

from ..agents.observer import summarize_tick
from ..memory.registry import MemoryStore
from ..protocol.router import GraphEdge, MessageRouter
from ..schemas.enums import MemoryKind
from ..schemas.models import AgentTurn, Message, Outcome, WorldState
from ..world.referee import Referee
from ..world.scenarios.base import BaseScenario

TickContext = dict[str, Any]
_REWARD_SALIENCE_SCALE = 50.0


@dataclass(frozen=True)
class TickDeps:
    """Shared, tick-invariant dependencies for the phase closures."""

    scenario: BaseScenario
    referee: Referee
    router: MessageRouter
    memory_store: MemoryStore
    citizens: dict[str, BaseAgent]
    rng: random.Random
    concurrency: int


def perceive(deps: TickDeps, ctx: TickContext) -> TickContext:
    """Project the world into a private perception for each acting agent."""
    state = WorldState.model_validate(ctx["state"])
    inboxes = ctx.get("inboxes", {})
    perceptions = {
        agent_id: deps.scenario.perceive(state, agent_id, _inbox(inboxes, agent_id)).model_dump(
            mode="json"
        )
        for agent_id in sorted(deps.scenario.acting_ids(state))
    }
    return {**ctx, "perceptions": perceptions, "inboxes": {}}


async def decide(deps: TickDeps, ctx: TickContext) -> TickContext:
    """Step every acting citizen in parallel (the core tick primitive)."""
    perceptions = ctx["perceptions"]
    acting = [deps.citizens[a] for a in perceptions if a in deps.citizens]
    if not acting:
        return {**ctx, "turns": {}}
    fan_out = Parallel(
        acting,
        input=DataType.STRUCTURED_JSON,
        max_concurrency=deps.concurrency,
        tolerate_failures=True,
    )
    combined = await fan_out.run(perceptions)
    return {**ctx, "turns": _collect_turns(combined.value)}


def route(deps: TickDeps, ctx: TickContext) -> TickContext:
    """Deliver this tick's messages into next-tick inboxes; record graph edges."""
    state = WorldState.model_validate(ctx["state"])
    turns = _load_turns(ctx)
    report = deps.router.route(turns, deps.scenario.alive_ids(state), state.tick)
    inboxes = {
        aid: [m.model_dump(mode="json") for m in msgs] for aid, msgs in report.inboxes.items()
    }
    edges = [vars(edge) for edge in report.edges]
    return {**ctx, "inboxes": inboxes, "edges": edges, "dropped": report.dropped}


def world(deps: TickDeps, ctx: TickContext) -> TickContext:
    """Screen legality, then apply the deterministic environment transition."""
    state = WorldState.model_validate(ctx["state"])
    legal_turns, attempts = deps.referee.filter_legal(state, _load_turns(ctx))
    next_state, outcomes = deps.scenario.apply(state, legal_turns, deps.rng)
    return {
        **ctx,
        "state": next_state.model_dump(mode="json"),
        "outcomes": {aid: o.model_dump(mode="json") for aid, o in outcomes.items()},
        "attempts": attempts,
    }


def referee(deps: TickDeps, ctx: TickContext) -> TickContext:
    """Authoritatively confirm terminal/winner and record illegal attempts."""
    state = WorldState.model_validate(ctx["state"])
    finalized = deps.referee.finalize(state, ctx.get("attempts", []))
    return {**ctx, "state": finalized.model_dump(mode="json")}


def remember(deps: TickDeps, ctx: TickContext) -> TickContext:
    """Write each agent's outcomes into its private episodic memory."""
    for agent_id, raw in ctx.get("outcomes", {}).items():
        memory = deps.memory_store.register(agent_id)
        if memory.ltm is None:
            continue
        outcome = Outcome.model_validate(raw)
        text = _episode_text(outcome)
        if text:
            memory.ltm.add(
                text, tick=outcome.tick, kind=MemoryKind.EPISODE, salience=_salience(outcome)
            )
    return ctx


def observe(deps: TickDeps, ctx: TickContext) -> TickContext:
    """Append a deterministic, non-participating tick summary."""
    edges = [_edge(e) for e in ctx.get("edges", [])]
    summary = summarize_tick(ctx.get("tick_index", 0), _load_turns(ctx), edges)
    return {**ctx, "summary": summary}


# --- helpers ------------------------------------------------------------------
def _inbox(inboxes: dict[str, Any], agent_id: str) -> list[Message]:
    return [Message.model_validate(m) for m in inboxes.get(agent_id, [])]


def _load_turns(ctx: TickContext) -> dict[str, AgentTurn]:
    return {aid: AgentTurn.model_validate(raw) for aid, raw in ctx.get("turns", {}).items()}


def _collect_turns(combined: dict[str, Any]) -> dict[str, Any]:
    turns: dict[str, Any] = {}
    for name, value in combined.items():
        agent_id = name.removeprefix("citizen_")
        turns[agent_id] = value if value else _noop(agent_id)
    return turns


def _noop(agent_id: str) -> dict[str, Any]:
    return {"agent_id": agent_id, "actions": [], "messages": [], "private_note": "(no-op)"}


def _episode_text(outcome: Outcome) -> str:
    return "; ".join(outcome.events)


def _salience(outcome: Outcome) -> float:
    return max(0.0, min(1.0, 0.5 + outcome.reward_signal / _REWARD_SALIENCE_SCALE))


def _edge(raw: dict[str, Any]) -> GraphEdge:
    return GraphEdge(**raw)
