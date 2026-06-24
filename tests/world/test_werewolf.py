"""Werewolf rules: phases, hidden roles, win conditions (PRD §6, §12 success)."""

from __future__ import annotations

import random

from ass_sim.config import AgentSpec
from ass_sim.schemas.enums import Scenario
from ass_sim.schemas.models import Action, AgentTurn
from ass_sim.world import Referee, get_scenario


def _scenario(seed: int = 7, n: int = 7):
    scenario = get_scenario(Scenario.WEREWOLF)
    specs = [AgentSpec(id=f"w{i}") for i in range(n)]
    state = scenario.initial_state(specs, seed=seed, params={"num_werewolves": 2})
    return scenario, Referee(scenario), state


def test_roles_and_information_walls():
    _scenario_obj, _, state = _scenario()
    wolves = [aid for aid, a in state.agents.items() if a.role == "werewolf"]
    assert len(wolves) == 2
    # Each wolf knows its fellow; villagers know no wolves.
    for wolf in wolves:
        assert set(state.agents[wolf].fellow_werewolves) == set(wolves) - {wolf}
    villager = next(aid for aid, a in state.agents.items() if a.role == "villager")
    assert state.agents[villager].fellow_werewolves == []


def test_only_wolves_act_at_night():
    scenario, _, state = _scenario()
    acting = scenario.acting_ids(state)
    assert all(state.agents[aid].role == "werewolf" for aid in acting)


def test_full_game_reaches_a_winner_with_zero_illegal_moves():
    scenario, referee, state = _scenario()
    roles = {aid: a.role for aid, a in state.agents.items()}
    rng = random.Random(7)
    illegal_total = 0
    for _ in range(40):
        acting = scenario.acting_ids(state)
        turns = {aid: _act(scenario, state, aid, roles) for aid in acting}
        legal, attempts = referee.filter_legal(state, turns)
        illegal_total += len(attempts)
        state, _ = scenario.apply(state, legal, rng)
        state = referee.finalize(state, attempts)
        if state.terminated:
            break
    assert state.terminated
    assert state.winner in {"villagers", "werewolves"}
    assert illegal_total == 0


def _act(scenario, state, agent_id, roles) -> AgentTurn:
    alive = scenario.alive_ids(state)
    if state.phase == "night":
        prey = next((a for a in sorted(alive) if roles[a] == "villager"), None)
        return AgentTurn(agent_id=agent_id, actions=[Action(type="kill", target=prey)])
    wolves = [a for a in sorted(alive) if roles[a] == "werewolf"]
    target = wolves[0] if wolves else None
    return AgentTurn(agent_id=agent_id, actions=[Action(type="vote", target=target)])
