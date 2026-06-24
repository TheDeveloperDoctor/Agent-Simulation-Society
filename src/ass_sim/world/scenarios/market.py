"""Resource market scenario: a continuous double auction for one good (PRD §6, §12).

Each trader holds currency, grain, and a private per-unit valuation. Each tick they bid
or ask one unit; the engine matches crossing orders at the midpoint price. Cleared prices
are recorded so the Observer can measure convergence to competitive equilibrium and
allocative efficiency (% of gains-from-trade realised).
"""

from __future__ import annotations

import random
from typing import Any, ClassVar

from ...config import AgentSpec
from ...schemas.enums import Scenario as ScenarioName
from ...schemas.models import AgentState, AgentTurn, Message, Outcome, Perception, WorldState
from .base import BaseScenario

_LEGAL = ["bid", "ask", "hold"]
_DEFAULTS = {"currency": 1000.0, "grain": 10.0, "value_low": 20.0, "value_high": 80.0}


class MarketScenario(BaseScenario):
    """Continuous double auction over synthetic grain."""

    name: ClassVar[ScenarioName] = ScenarioName.MARKET

    def initial_state(
        self, agents: list[AgentSpec], seed: int, params: dict[str, Any]
    ) -> WorldState:
        cfg = {**_DEFAULTS, **params}
        valuations = _spread(len(agents), cfg["value_low"], cfg["value_high"])
        states: dict[str, AgentState] = {}
        for spec, valuation in zip(agents, valuations, strict=True):
            states[spec.id] = AgentState(
                role=spec.role or "trader",
                goal=spec.goal or "Maximise trading surplus (buy below value, sell above).",
                currency=cfg["currency"],
                inventory={"grain": cfg["grain"]},
                valuation=valuation,
            )
        return WorldState(
            scenario=self.name,
            phase="trade",
            rng_seed=seed,
            public={"trade_prices": [], "last_mid": None, "equilibrium": cfg.get("equilibrium")},
            agents=states,
        )

    def legal_actions(self, state: WorldState, agent_id: str) -> list[str]:
        return list(_LEGAL)

    def perceive(self, state: WorldState, agent_id: str, inbox: list[Message]) -> Perception:
        agent = state.agents[agent_id]
        prices = state.public["trade_prices"]
        recent = prices[-5:]
        summary = (
            f"Market tick {state.tick}. Recent clear prices: {recent or 'none'}. "
            f"You hold {agent.inventory.get('grain', 0)} grain and {agent.currency:.0f} currency."
        )
        return Perception(
            tick=state.tick,
            agent_id=agent_id,
            role=agent.role,
            goal=agent.goal,
            world_summary=summary,
            legal_actions=self.legal_actions(state, agent_id),
            inbox=inbox,
            private_knowledge={"your_valuation": agent.valuation, "recent_prices": recent},
        )

    def apply(
        self, state: WorldState, turns: dict[str, AgentTurn], rng: random.Random
    ) -> tuple[WorldState, dict[str, Outcome]]:
        nxt = state.model_copy(deep=True)
        nxt.tick = state.tick + 1
        outcomes = {aid: Outcome(agent_id=aid, tick=nxt.tick) for aid in state.agents}
        bids, asks = _collect_orders(turns)
        self._match(nxt, bids, asks, outcomes)
        return nxt, outcomes

    def _match(
        self,
        state: WorldState,
        bids: list[tuple[str, float]],
        asks: list[tuple[str, float]],
        outcomes: dict[str, Outcome],
    ) -> None:
        bids.sort(key=lambda o: (-o[1], o[0]))  # highest price first, stable by id
        asks.sort(key=lambda o: (o[1], o[0]))  # lowest price first
        i = j = 0
        while i < len(bids) and j < len(asks) and bids[i][1] >= asks[j][1]:
            buyer, bid = bids[i]
            seller, ask = asks[j]
            price = round((bid + ask) / 2, 4)
            if self._execute(state, buyer, seller, price, outcomes):
                state.public["trade_prices"].append(price)
                state.public["last_mid"] = price
            i += 1
            j += 1

    @staticmethod
    def _execute(
        state: WorldState, buyer: str, seller: str, price: float, outcomes: dict[str, Outcome]
    ) -> bool:
        b, s = state.agents[buyer], state.agents[seller]
        if buyer == seller or b.currency < price or s.inventory.get("grain", 0.0) < 1.0:
            return False
        b.currency -= price
        s.currency += price
        b.inventory["grain"] = b.inventory.get("grain", 0.0) + 1.0
        s.inventory["grain"] = s.inventory.get("grain", 0.0) - 1.0
        outcomes[buyer].reward_signal += _valuation(b) - price
        outcomes[seller].reward_signal += price - _valuation(s)
        outcomes[buyer].events.append(f"Bought 1 grain @ {price} from {seller}.")
        outcomes[seller].events.append(f"Sold 1 grain @ {price} to {buyer}.")
        return True

    def check_terminal(self, state: WorldState) -> tuple[bool, str | None]:
        return state.terminated, state.winner


def _collect_orders(
    turns: dict[str, AgentTurn],
) -> tuple[list[tuple[str, float]], list[tuple[str, float]]]:
    bids: list[tuple[str, float]] = []
    asks: list[tuple[str, float]] = []
    for aid, turn in turns.items():
        for action in turn.actions:
            price = action.params.get("price")
            if action.type == "bid" and price is not None:
                bids.append((aid, float(price)))
            elif action.type == "ask" and price is not None:
                asks.append((aid, float(price)))
    return bids, asks


def _valuation(agent: AgentState) -> float:
    """A market agent always has a valuation; fall back to 0.0 only to satisfy typing."""
    return agent.valuation if agent.valuation is not None else 0.0


def _spread(count: int, low: float, high: float) -> list[float]:
    """Deterministic even spread of valuations across [low, high]."""
    if count == 1:
        return [(low + high) / 2]
    step = (high - low) / (count - 1)
    return [round(low + step * i, 4) for i in range(count)]
