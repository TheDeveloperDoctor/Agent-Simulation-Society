"""Negotiation rules: proposals, acceptance, deterministic settlement."""

from __future__ import annotations

import random

from ass_sim.config import AgentSpec
from ass_sim.schemas.enums import Scenario
from ass_sim.schemas.models import Action, AgentTurn
from ass_sim.world import Referee, get_scenario


def _scenario():
    scenario = get_scenario(Scenario.NEGOTIATION)
    specs = [AgentSpec(id=i) for i in ("a1", "a2", "a3")]
    return scenario, Referee(scenario), scenario.initial_state(specs, seed=1, params={"pie": 100})


def test_accepting_an_offer_strikes_a_deal_and_allocates():
    scenario, _referee, state = _scenario()
    rng = random.Random(1)
    propose = {
        "a3": AgentTurn(
            agent_id="a3", actions=[Action(type="propose", target="a1", params={"give": 40})]
        )
    }
    state, _ = scenario.apply(state, propose, rng)
    accept = {
        "a1": AgentTurn(agent_id="a1", actions=[Action(type="accept", params={"from": "a3"})])
    }
    state, outcomes = scenario.apply(state, accept, rng)
    assert state.terminated and state.winner == "deal"
    assert state.agents["a1"].currency == 40.0
    assert state.agents["a3"].currency == 60.0
    assert outcomes["a1"].reward_signal == 0.4


def test_accepting_a_nonexistent_offer_does_nothing():
    scenario, _referee, state = _scenario()
    accept = {
        "a1": AgentTurn(agent_id="a1", actions=[Action(type="accept", params={"from": "a2"})])
    }
    state, _ = scenario.apply(state, accept, random.Random(1))
    assert not state.terminated
