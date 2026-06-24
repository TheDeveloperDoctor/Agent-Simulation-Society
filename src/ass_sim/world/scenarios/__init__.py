"""Scenario registry: maps the scenario name to its deterministic rules."""

from __future__ import annotations

from ...schemas.enums import Scenario
from .base import BaseScenario
from .market import MarketScenario
from .negotiation import NegotiationScenario
from .werewolf import WerewolfScenario

_REGISTRY: dict[Scenario, BaseScenario] = {
    Scenario.NEGOTIATION: NegotiationScenario(),
    Scenario.MARKET: MarketScenario(),
    Scenario.WEREWOLF: WerewolfScenario(),
}


def get_scenario(name: Scenario) -> BaseScenario:
    """Return the singleton scenario for *name* (scenarios are stateless)."""
    if name not in _REGISTRY:
        raise KeyError(f"unknown scenario {name!r}")
    return _REGISTRY[name]


__all__ = [
    "BaseScenario",
    "MarketScenario",
    "NegotiationScenario",
    "WerewolfScenario",
    "get_scenario",
]
