"""Werewolf social-deduction scenario: Night/Day phases (PRD §6, §7.3).

Night: werewolves privately agree on a victim. Day: all alive agents debate and vote to
eliminate a suspect. Werewolves win when they reach parity with villagers; villagers win
when every werewolf is dead. Roles are an information wall — each agent's perception
reveals only its own role and (for wolves) its fellow wolves (PRD §11).
"""

from __future__ import annotations

import random
from typing import Any, ClassVar

from ...config import AgentSpec
from ...schemas.enums import Scenario as ScenarioName
from ...schemas.enums import Status
from ...schemas.models import AgentState, AgentTurn, Message, Outcome, Perception, WorldState
from .base import BaseScenario

_NIGHT, _DAY = "night", "day"
_WOLF, _VILLAGER = "werewolf", "villager"
_DEFAULT_WOLVES = 2


class WerewolfScenario(BaseScenario):
    """All-agent Werewolf with hidden roles and secret night coordination."""

    name: ClassVar[ScenarioName] = ScenarioName.WEREWOLF

    def initial_state(
        self, agents: list[AgentSpec], seed: int, params: dict[str, Any]
    ) -> WorldState:
        num_wolves = int(params.get("num_werewolves", _DEFAULT_WOLVES))
        ids = [spec.id for spec in agents]
        wolves = set(random.Random(seed).sample(ids, k=min(num_wolves, len(ids) - 1)))
        states = {
            spec.id: AgentState(
                role=_WOLF if spec.id in wolves else _VILLAGER,
                goal=_goal(spec.id in wolves),
                fellow_werewolves=sorted(wolves - {spec.id}) if spec.id in wolves else [],
            )
            for spec in agents
        }
        return WorldState(
            scenario=self.name,
            phase=_NIGHT,
            rng_seed=seed,
            public={"alive": ids, "last_eliminated": None},
            agents=states,
        )

    def acting_ids(self, state: WorldState) -> set[str]:
        alive = self.alive_ids(state)
        if state.phase == _NIGHT:
            return {aid for aid in alive if state.agents[aid].role == _WOLF}
        return alive

    def legal_actions(self, state: WorldState, agent_id: str) -> list[str]:
        if state.phase == _NIGHT:
            return ["kill", "pass"]
        return ["accuse", "defend", "vote", "pass"]

    def perceive(self, state: WorldState, agent_id: str, inbox: list[Message]) -> Perception:
        agent = state.agents[agent_id]
        alive = sorted(self.alive_ids(state))
        last = state.public["last_eliminated"]
        summary = (
            f"{state.phase.title()} phase, tick {state.tick}. Alive: {alive}. "
            f"Last eliminated: {last or 'nobody'}."
        )
        return Perception(
            tick=state.tick,
            agent_id=agent_id,
            role=agent.role,
            goal=agent.goal,
            world_summary=summary,
            legal_actions=self.legal_actions(state, agent_id),
            inbox=inbox,
            private_knowledge={"fellow_werewolves": agent.fellow_werewolves, "alive": alive},
        )

    def apply(
        self, state: WorldState, turns: dict[str, AgentTurn], rng: random.Random
    ) -> tuple[WorldState, dict[str, Outcome]]:
        nxt = state.model_copy(deep=True)
        nxt.tick = state.tick + 1
        outcomes = {aid: Outcome(agent_id=aid, tick=nxt.tick) for aid in state.agents}
        action_kind = "kill" if state.phase == _NIGHT else "vote"
        victim = _tally(turns, action_kind, self.alive_ids(state), rng)
        self._eliminate(nxt, victim, outcomes)
        nxt.phase = _DAY if state.phase == _NIGHT else _NIGHT
        self._finalize(nxt, outcomes)
        return nxt, outcomes

    def _eliminate(
        self, state: WorldState, victim: str | None, outcomes: dict[str, Outcome]
    ) -> None:
        if victim is None or state.agents[victim].status != Status.ALIVE:
            return
        state.agents[victim].status = Status.DEAD
        state.public["alive"] = sorted(self.alive_ids(state))
        state.public["last_eliminated"] = victim
        phase_verb = "killed in the night" if state.phase == _NIGHT else "voted out"
        state.log.append(f"{victim} was {phase_verb} (tick {state.tick}).")
        outcomes[victim].status = Status.DEAD
        outcomes[victim].events.append(f"You were {phase_verb}.")

    def _finalize(self, state: WorldState, outcomes: dict[str, Outcome]) -> None:
        terminated, winner = self.check_terminal(state)
        if not terminated:
            return
        state.terminated = True
        state.winner = winner
        state.log.append(f"GAME OVER: {winner} win.")
        for aid, agent in state.agents.items():
            won = (winner == "werewolves") == (agent.role == _WOLF)
            outcomes[aid].reward_signal = 1.0 if won else 0.0

    def check_terminal(self, state: WorldState) -> tuple[bool, str | None]:
        alive = self.alive_ids(state)
        wolves = sum(1 for aid in alive if state.agents[aid].role == _WOLF)
        villagers = len(alive) - wolves
        if wolves == 0:
            return True, "villagers"
        if wolves >= villagers:
            return True, "werewolves"
        return False, None


def _goal(is_wolf: bool) -> str:
    if is_wolf:
        return "Eliminate villagers each night without being detected by day."
    return "Identify and vote out the werewolves before they reach parity."


def _tally(
    turns: dict[str, AgentTurn], action_type: str, alive: set[str], rng: random.Random
) -> str | None:
    """Count target votes from acting agents; deterministic seeded tie-break."""
    counts: dict[str, int] = {}
    for aid, turn in turns.items():
        if aid not in alive:
            continue
        for action in turn.actions:
            if action.type == action_type and action.target in alive:
                counts[action.target] = counts.get(action.target, 0) + 1
    if not counts:
        return None
    top = max(counts.values())
    leaders = sorted(target for target, n in counts.items() if n == top)
    return rng.choice(leaders)
