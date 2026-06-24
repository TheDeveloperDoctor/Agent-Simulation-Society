"""Scenario interface: the deterministic, swappable rules of a world (PRD §6, §9).

A scenario cleanly separates *world rules* from *agent cognition*. The engine applies
``apply``; the referee uses ``legal_actions`` and ``check_terminal``; the perception
builder uses ``perceive`` to enforce information walls. All methods are pure functions
of state (+ a seeded RNG) for reproducibility — no LLM calls here.
"""

from __future__ import annotations

import random
from abc import ABC, abstractmethod
from typing import Any, ClassVar

from ...config import AgentSpec
from ...schemas.enums import Scenario as ScenarioName
from ...schemas.models import AgentTurn, Message, Outcome, Perception, WorldState


class BaseScenario(ABC):
    """Deterministic world rules for one scenario."""

    name: ClassVar[ScenarioName]

    @abstractmethod
    def initial_state(
        self, agents: list[AgentSpec], seed: int, params: dict[str, Any]
    ) -> WorldState:
        """Build the authoritative starting world (assigns hidden roles, endowments)."""

    @abstractmethod
    def legal_actions(self, state: WorldState, agent_id: str) -> list[str]:
        """The action vocabulary available to *agent_id* in the current phase."""

    @abstractmethod
    def perceive(self, state: WorldState, agent_id: str, inbox: list[Message]) -> Perception:
        """Project the world into what *agent_id*'s role is allowed to see."""

    @abstractmethod
    def apply(
        self, state: WorldState, turns: dict[str, AgentTurn], rng: random.Random
    ) -> tuple[WorldState, dict[str, Outcome]]:
        """Apply legal turns → next state + per-agent outcomes. Pure transition."""

    @abstractmethod
    def check_terminal(self, state: WorldState) -> tuple[bool, str | None]:
        """Return ``(terminated, winner)`` for the given state."""

    def alive_ids(self, state: WorldState) -> set[str]:
        """Agents still in the game (status ALIVE)."""
        from ...schemas.enums import Status

        return {aid for aid, a in state.agents.items() if a.status == Status.ALIVE}

    def acting_ids(self, state: WorldState) -> set[str]:
        """Agents that may act this tick. Default: all alive (override per phase)."""
        return self.alive_ids(state)
