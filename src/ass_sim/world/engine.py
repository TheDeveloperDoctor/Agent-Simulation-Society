"""World engine — the deterministic environment transition (PRD §6b).

A pure function of ``(state, legal_turns, rng) → (next_state, outcomes)``. It applies the
physics/economics of the scenario; it does not judge legality (the referee does) or LLM
anything. Determinism (seeded RNG) is what makes runs config-reproducible (PRD §8).
"""

from __future__ import annotations

import random

from ..schemas.models import AgentTurn, Outcome, WorldState
from .referee import Referee
from .scenarios.base import BaseScenario


def step(
    scenario: BaseScenario,
    referee: Referee,
    state: WorldState,
    turns: dict[str, AgentTurn],
    rng: random.Random,
) -> tuple[WorldState, dict[str, Outcome]]:
    """Advance the world one step: screen legality, apply, then finalize."""
    legal_turns, attempts = referee.filter_legal(state, turns)
    next_state, outcomes = scenario.apply(state, legal_turns, rng)
    next_state = referee.finalize(next_state, attempts)
    return next_state, outcomes
