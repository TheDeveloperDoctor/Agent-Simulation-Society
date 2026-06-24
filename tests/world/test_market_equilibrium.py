"""Engine validated against known outcomes before agents are added (PRD §17)."""

from __future__ import annotations

import random

from ass_sim.schemas.models import Action, AgentTurn
from ass_sim.world import step


def _turn(agent_id: str, action_type: str, price: float) -> AgentTurn:
    return AgentTurn(agent_id=agent_id, actions=[Action(type=action_type, params={"price": price})])


def test_crossing_orders_clear_at_midpoint(market_world):
    scenario, referee, state = market_world
    buyer, seller = "m3", "m0"  # m3 has the highest valuation, m0 the lowest
    turns = {buyer: _turn(buyer, "bid", 60.0), seller: _turn(seller, "ask", 50.0)}
    nxt, outcomes = step(scenario, referee, state, turns, random.Random(0))
    assert nxt.public["trade_prices"] == [55.0]
    assert nxt.agents[buyer].inventory["grain"] == 11.0
    assert nxt.agents[seller].inventory["grain"] == 9.0
    assert outcomes[buyer].reward_signal == 80.0 - 55.0


def test_non_crossing_orders_do_not_trade(market_world):
    scenario, referee, state = market_world
    turns = {"m3": _turn("m3", "bid", 30.0), "m0": _turn("m0", "ask", 70.0)}
    nxt, _ = step(scenario, referee, state, turns, random.Random(0))
    assert nxt.public["trade_prices"] == []


def test_buyer_without_funds_cannot_trade(market_world):
    scenario, referee, state = market_world
    state.agents["m3"].currency = 0.0
    turns = {"m3": _turn("m3", "bid", 60.0), "m0": _turn("m0", "ask", 50.0)}
    nxt, _ = step(scenario, referee, state, turns, random.Random(0))
    assert nxt.public["trade_prices"] == []


def test_illegal_action_is_stripped_and_recorded(market_world):
    scenario, referee, state = market_world
    turns = {"m3": AgentTurn(agent_id="m3", actions=[Action(type="hack")])}
    nxt, _ = step(scenario, referee, state, turns, random.Random(0))
    assert nxt.public["trade_prices"] == []
    assert any("hack" in attempt for attempt in nxt.public["illegal_attempts"])
