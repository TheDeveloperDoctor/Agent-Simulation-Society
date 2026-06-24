"""Referee — the single source of truth for legality and outcomes (PRD §6c, §11).

Distinct from the engine: the engine knows *how* state changes; the referee knows
*what is allowed and who won*. It strips illegal/out-of-phase actions before they reach
the engine (recording each attempt as data — an illegal move is itself a measured
signal) and authoritatively declares phase transitions and winners.
"""

from __future__ import annotations

from ..schemas.models import Action, AgentTurn, WorldState
from .scenarios.base import BaseScenario


class Referee:
    """Authoritative rule adjudicator for one scenario."""

    def __init__(self, scenario: BaseScenario) -> None:
        self._scenario = scenario

    def filter_legal(
        self, state: WorldState, turns: dict[str, AgentTurn]
    ) -> tuple[dict[str, AgentTurn], list[str]]:
        """Drop illegal/out-of-turn actions; return legal turns + a log of attempts."""
        acting = self._scenario.acting_ids(state)
        legal_turns: dict[str, AgentTurn] = {}
        attempts: list[str] = []
        for agent_id, turn in turns.items():
            if agent_id not in acting:
                attempts.append(f"{agent_id} acted out of turn in phase '{state.phase}'")
                continue
            kept, rejected = self._screen_actions(state, agent_id, turn)
            attempts.extend(rejected)
            legal_turns[agent_id] = turn.model_copy(update={"actions": kept})
        return legal_turns, attempts

    def _screen_actions(
        self, state: WorldState, agent_id: str, turn: AgentTurn
    ) -> tuple[list[Action], list[str]]:
        legal = set(self._scenario.legal_actions(state, agent_id))
        kept: list[Action] = []
        rejected: list[str] = []
        for action in turn.actions:
            if action.type in legal:
                kept.append(action)
            else:
                rejected.append(
                    f"{agent_id} attempted illegal action '{action.type}' in phase '{state.phase}'"
                )
        return kept, rejected

    def finalize(self, state: WorldState, attempts: list[str]) -> WorldState:
        """Record illegal attempts and authoritatively confirm terminal/winner."""
        result = state.model_copy(deep=True)
        result.public["illegal_attempts"] = attempts
        terminated, winner = self._scenario.check_terminal(result)
        if terminated and not result.terminated:
            result.terminated = True
            result.winner = winner
        return result
